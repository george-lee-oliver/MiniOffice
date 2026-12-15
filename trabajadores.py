from pathlib import Path

def contar_texto(texto):
    return len(texto.split()), len(texto)


def analizar_archivos(rutas, salida, cancelar):
    try:
        for ruta in rutas:
            if cancelar.is_set():
                break
            try:
                with open(ruta, "r", encoding="utf-8") as archivo:
                    texto = archivo.read()
            except (OSError, UnicodeDecodeError):
                salida.put({"tipo": "error", "archivo": Path(ruta).name})
                continue
            palabras, caracteres = contar_texto(texto)
            salida.put({"tipo": "resultado", "archivo": Path(ruta).name, "palabras": palabras, "caracteres": caracteres})
    finally:
        salida.put({"tipo": "fin"})
