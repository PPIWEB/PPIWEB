#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Actualizador automático de capas para el Mapa Web PPIWEB (GitHub Pages) - v2.
Lee archivos *.json colocados en la carpeta "nuevas_fracciones/" e inserta
automáticamente la nueva fracción en los 5 archivos dentro de "layers/":
  1. layers/F_0.js
  2. layers/COMBINADO_3.js
  3. layers/MANZANAS_4.js
  4. layers/FRACCION_5.js
  5. layers/NOMBREFRACCION_6.js

Novedad v2:
  - Si la fracción ya existía y el JSON trae "actualizar_punto": true,
    actualiza automáticamente las coordenadas del punto en FRACCION_5.js
    y NOMBREFRACCION_6.js sin duplicar registros.

Sin dependencias externas (usa únicamente la biblioteca estándar de Python 3).
"""

import json
import os
import re
import shutil
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
LAYERS_DIR = BASE_DIR / "layers"
INBOX_DIR = BASE_DIR / "nuevas_fracciones"
PROCESSED_DIR = INBOX_DIR / "procesados"


def insertar_en_array_features(texto: str, bloque_item: str, estilo_compacto: bool = False) -> str:
    idx_close = texto.rfind("]")
    if idx_close == -1:
        raise ValueError("No se encontró el cierre ']' del array 'features'.")

    antes = texto[:idx_close]
    despues = texto[idx_close:]
    antes_limpio = antes.rstrip(" \t\r\n\u00a0")

    if antes_limpio.endswith("["):
        separador = "" if estilo_compacto else "\n"
    elif antes_limpio.endswith(","):
        separador = "" if estilo_compacto else "\n"
    else:
        separador = "," if estilo_compacto else ",\n"

    if estilo_compacto:
        return antes_limpio + separador + bloque_item.strip() + despues
    else:
        ultimo_nl = antes.rfind("\n")
        if ultimo_nl != -1:
            indent_cierre = antes[ultimo_nl + 1:].replace("\u00a0", "")
        else:
            indent_cierre = "  "
        return antes_limpio + separador + bloque_item.rstrip() + "\n" + indent_cierre + despues


def actualizar_coordenada_punto(texto: str, prop_key: str, prop_val: str, nuevo_punto: list) -> tuple[str, bool]:
    """
    Busca el Feature cuyo properties contiene prop_key: prop_val y reemplaza
    sus coordinates: [lon, lat] por nuevo_punto.
    """
    lon, lat = nuevo_punto
    patron = re.compile(
        rf'({prop_key}"?\s*:\s*"{re.escape(prop_val)}"[\s\S]{{0,250}}?coordinates"?\s*:\s*\[\s*)[-\d.]+\s*,\s*[-\d.]+(\s*\])',
        re.MULTILINE,
    )
    nuevo_texto, count = patron.subn(rf"\g<1>{lon}, {lat}\g<2>", texto, count=1)
    return nuevo_texto, (count > 0 and nuevo_texto != texto)


def construir_f_0(paq: dict) -> str:
    nombre_f0 = paq.get("nombre_f0") or f'{paq["nombre"]}- {paq.get("distrito", "")}'.strip(" -")
    coords_lines = ",\n".join(f"              [{c[0]}, {c[1]}]" for c in paq["perimetro"])
    return (
        "    {\n"
        '      type: "Feature",\n'
        f'      properties: {{ F: "{nombre_f0}" }},\n'
        "      geometry: {\n"
        '        type: "MultiPolygon",\n'
        "        coordinates: [\n"
        "          [\n"
        "            [\n"
        f"{coords_lines},\n"
        "            ],\n"
        "          ],\n"
        "        ],\n"
        "      },\n"
        "    },"
    )


def construir_fraccion_5(paq: dict) -> str:
    lon, lat = paq["punto"]
    codigo = str(paq["codigo"])
    return (
        "    {\n"
        '      type: "Feature",\n'
        f'      properties: {{ FRACCION: "{codigo}" }},\n'
        "      geometry: {\n"
        '        type: "Point",\n'
        f"        coordinates: [{lon}, {lat}],\n"
        "      },\n"
        "    },"
    )


def construir_nombre_fraccion_6(paq: dict) -> str:
    lon, lat = paq["punto"]
    nombre = paq["nombre"]
    return (
        "    {\n"
        '      type: "Feature",\n'
        f'      properties: {{ NAME: "{nombre}" }},\n'
        "      geometry: {\n"
        '        type: "Point",\n'
        f"        coordinates: [{lon}, {lat}],\n"
        "      },\n"
        "    },"
    )


def construir_manzanas_4(paq: dict, es_multilinea: bool) -> str:
    if not es_multilinea:
        bloques = []
        for mz in paq["manzanas"]:
            ft = {
                "type": "Feature",
                "properties": {"id": str(mz["id"])},
                "geometry": {
                    "type": "MultiPolygon",
                    "coordinates": [[mz["coordenadas"]]],
                },
            }
            bloques.append(json.dumps(ft, separators=(",", ":"), ensure_ascii=False))
        return ",".join(bloques)
    else:
        bloques = []
        for mz in paq["manzanas"]:
            coords_lines = ",\n".join(f"              [{c[0]}, {c[1]}]" for c in mz["coordenadas"])
            bloques.append(
                "    {\n"
                '      type: "Feature",\n'
                f'      properties: {{ id: "{mz["id"]}" }},\n'
                "      geometry: {\n"
                '        type: "MultiPolygon",\n'
                "        coordinates: [\n"
                "          [\n"
                "            [\n"
                f"{coords_lines},\n"
                "            ],\n"
                "          ],\n"
                "        ],\n"
                "      },\n"
                "    },"
            )
        return "\n".join(bloques)


def construir_combinado_3(paq: dict) -> str:
    bloques = []
    for lt in paq["lotes"]:
        ft = {
            "type": "Feature",
            "properties": {
                "ID": str(lt["ID"]),
                "Manzana": str(lt["Manzana"]),
                "Lote": str(lt["Lote"]),
                "Superficie": str(lt.get("Superficie", "")),
                "Estado": str(lt.get("Estado", "Libre")),
                "Cuota": str(lt.get("Cuota", "")),
                "Total": str(lt.get("Total", "0")),
                "Descuento": str(lt.get("Descuento", "50%")),
                "Contado": str(lt.get("Contado", "0Gs.")),
            },
            "geometry": {
                "type": "MultiPolygon",
                "coordinates": [[lt["coordenadas"]]],
            },
        }
        raw = json.dumps(ft, indent=2, ensure_ascii=False)
        bloques.append("\n".join("    " + line for line in raw.splitlines()))
    return ",\n".join(bloques)


def ya_existe_en_texto(texto: str, patron_regex: str) -> bool:
    return re.search(patron_regex, texto) is not None


def resolver_archivo_capa(nombre_esperado: str) -> Path | None:
    directo = LAYERS_DIR / nombre_esperado
    if directo.exists():
        return directo
    objetivo = nombre_esperado.lower()
    for p in LAYERS_DIR.iterdir():
        if p.is_file() and p.name.lower() == objetivo:
            return p
    return None


def guardar_atomico(ruta_js: Path, nuevo_contenido: str) -> None:
    ruta_tmp = ruta_js.with_suffix(".js.tmp")
    ruta_tmp.write_text(nuevo_contenido, encoding="utf-8")
    os.replace(ruta_tmp, ruta_js)


def procesar_paquete(ruta_json: Path) -> bool:
    print("\n============================================================")
    print(f"Procesando paquete: {ruta_json.name}")
    print("============================================================")

    with open(ruta_json, "r", encoding="utf-8") as f:
        paq = json.load(f)

    codigo = str(paq["codigo"])
    nombre = paq["nombre"]
    nombre_f0 = paq.get("nombre_f0") or nombre
    actualizar_punto = bool(paq.get("actualizar_punto", False))
    primer_id_lote = str(paq["lotes"][0]["ID"]) if paq.get("lotes") else f"{codigo}-1-1"

    print(f"  Fracción : {nombre} (Código {codigo})")
    print(f"  Ubicación: {paq.get('distrito', '')}, {paq.get('departamento', '')}")
    print(f"  Manzanas : {len(paq.get('manzanas', []))} | Lotes/Polígonos: {len(paq.get('lotes', []))}")

    archivos_plan = [
        (
            "F_0.js",
            rf'(?:F\s*:\s*"{re.escape(nombre_f0)}"|"{re.escape(codigo)}-\s*)',
            lambda txt: insertar_en_array_features(txt, construir_f_0(paq), estilo_compacto=False),
            None,
        ),
        (
            "FRACCION_5.js",
            rf'FRACCION"?\s*:\s*"{re.escape(codigo)}"',
            lambda txt: insertar_en_array_features(txt, construir_fraccion_5(paq), estilo_compacto=False),
            ("FRACCION", codigo),
        ),
        (
            "NOMBREFRACCION_6.js",
            rf'NAME"?\s*:\s*"{re.escape(nombre)}"',
            lambda txt: insertar_en_array_features(txt, construir_nombre_fraccion_6(paq), estilo_compacto=False),
            ("NAME", nombre),
        ),
        (
            "MANZANAS_4.js",
            re.escape(f"{paq['manzanas'][0]['coordenadas'][0][0]:.8f}") if paq.get("manzanas") else "__NUNCA__",
            lambda txt: insertar_en_array_features(
                txt,
                construir_manzanas_4(paq, es_multilinea=(txt.count("\n") > 10)),
                estilo_compacto=(txt.count("\n") <= 10),
            ),
            None,
        ),
        (
            "COMBINADO_3.js",
            rf'"ID"\s*:\s*"{re.escape(primer_id_lote)}"',
            lambda txt: insertar_en_array_features(txt, construir_combinado_3(paq), estilo_compacto=False),
            None,
        ),
    ]

    cambios_realizados = 0
    for nombre_archivo, patron_dup, fn_actualizar, info_punto in archivos_plan:
        ruta_js = resolver_archivo_capa(nombre_archivo)
        if ruta_js is None:
            print(f"  [AVISO] No se encontró layers/{nombre_archivo} -> se omite.")
            continue

        contenido = ruta_js.read_text(encoding="utf-8")

        if ya_existe_en_texto(contenido, patron_dup):
            if actualizar_punto and info_punto is not None:
                prop_key, prop_val = info_punto
                nuevo_contenido, cambio = actualizar_coordenada_punto(contenido, prop_key, prop_val, paq["punto"])
                if cambio:
                    guardar_atomico(ruta_js, nuevo_contenido)
                    print(f"  [ACTUALIZADO] {ruta_js.name}: coordenada del punto movida a {paq['punto']}.")
                    cambios_realizados += 1
                else:
                    print(f"  [OMITIDO] {ruta_js.name}: el punto de la fracción {codigo} ya estaba actualizado.")
            else:
                print(f"  [OMITIDO] {ruta_js.name}: la fracción {codigo} ya estaba cargada.")
            continue

        nuevo_contenido = fn_actualizar(contenido)
        guardar_atomico(ruta_js, nuevo_contenido)
        print(f"  [OK] {ruta_js.name} actualizado correctamente.")
        cambios_realizados += 1

    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    destino = PROCESSED_DIR / ruta_json.name
    shutil.move(str(ruta_json), str(destino))
    print(f"  -> Paquete movido a: nuevas_fracciones/procesados/{ruta_json.name}")
    return cambios_realizados > 0


def main():
    print("============================================================")
    print("   ACTUALIZADOR AUTOMÁTICO DE PLANOS (PPIWEB / GITHUB) v2")
    print("============================================================")

    if not LAYERS_DIR.exists():
        print(f"\n[ERROR] No se encontró la carpeta 'layers/' en: {BASE_DIR}")
        print("Asegúrate de colocar 'agregar_fraccion_ppi.py' y 'actualizar_mapa_ppi.bat'")
        print("en la carpeta raíz de tu repositorio (al mismo nivel que 'index.html' y 'layers/').")
        sys.exit(1)

    INBOX_DIR.mkdir(exist_ok=True)
    PROCESSED_DIR.mkdir(exist_ok=True)

    paquetes = sorted(INBOX_DIR.glob("*.json"))
    if not paquetes:
        print(f"\nNo hay archivos .json nuevos en: {INBOX_DIR}")
        print("Copia el archivo .json dentro de 'nuevas_fracciones/'")
        print("y vuelve a ejecutar 'actualizar_mapa_ppi.bat'.")
        return

    print(f"\nSe encontraron {len(paquetes)} paquete(s) nuevo(s) para cargar.")
    for ruta_json in paquetes:
        try:
            procesar_paquete(ruta_json)
        except Exception as e:
            print(f"\n[ERROR] Falló al procesar {ruta_json.name}: {e}")
            sys.exit(1)

    print("\n============================================================")
    print("¡LISTO! Ya puedes abrir index.html para verificar el mapa")
    print("y luego hacer Commit + Push a GitHub.")
    print("============================================================")


if __name__ == "__main__":
    main()
