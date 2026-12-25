#!/usr/bin/env python3
"""Revisa un aporte a Metrallo City. No instala nada ni ejecuta nada de lo que revisa: solo lo lee.

  python3 herramientas/revisa.py --usuario SU_USUARIO        lo suyo, como está en su computador
  python3 herramientas/revisa.py --usuario X --base A --head B      lo que cambia entre dos commits (así revisa GitHub)

Termina en 0 si todo está bien, y en 1 si hay algo por arreglar."""
import argparse, json, math, os, re, stat, subprocess, sys, unicodedata, zlib

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERMISO = "v1"
CLASES = ("avisos", "rutas", "frases")
SITUACIONES = ("choque", "casi_choca", "saludo", "le_roban_la_moto", "gana_la_carrera", "pierde_la_carrera", "trancon", "aguacero")
VEHICULOS = ("moto", "carro", "los_dos")
ANCHO, ALTO, PESO = 1024, 512, 1_600_000
ZONA = (6.155, 6.245, -75.612, -75.500)          # sur, norte, oeste, este: de Envigado a San Diego, y Las Palmas
NOMBRE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
USUARIO = re.compile(r"[a-z0-9](?:-?[a-z0-9]){0,38}\Z")
TEXTO = re.compile(r"[0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ .,;:¡!¿?'\"()%$&+/#°-]+\Z")
CONTACTO = re.compile(r"https?|www\.|\.(?:com|co|net|org|city|app|io|gg)\b|\d[\d .-]{6,}\d", re.I)


class Malo(Exception):
    pass


def git(*a):
    return subprocess.run(("git", "-C", AQUI, "--no-replace-objects") + a, check=True, capture_output=True).stdout


# ---------- leer, sin confiar ----------

def estricto(pares):
    d = {}
    for k, v in pares:
        if k in d: raise Malo("el campo «%s» está repetido" % k)
        d[k] = v
    return d


def nada(x):
    raise Malo("hay un número que no sirve: %s" % x)


def lee_json(b, campos):
    if len(b) > 4096: raise Malo("pesa más de 4 KB")
    try: d = json.loads(b.decode("utf-8"), object_pairs_hook=estricto, parse_constant=nada)
    except UnicodeDecodeError: raise Malo("no está en UTF-8")
    except (ValueError, RecursionError): raise Malo("no es un JSON válido")
    if not isinstance(d, dict): raise Malo("tiene que ser un objeto, entre llaves")
    faltan, sobran = sorted(set(campos) - set(d)), sorted(set(d) - set(campos))
    if faltan: raise Malo("faltan campos: " + ", ".join(faltan))
    if sobran: raise Malo("sobran campos: %d. Solo van estos: %s" % (len(sobran), ", ".join(campos)))
    return d


def marcas():
    with open(os.path.join(AQUI, "herramientas", "marcas.txt"), encoding="utf-8") as f:
        return [pelado(x) for x in f.read().split("\n") if x.strip() and not x.startswith("#")]


def pelado(t):
    t = unicodedata.normalize("NFD", t.lower()); return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in t if not unicodedata.combining(c))))


def texto(d, k, mini, maxi):
    t = d[k]
    if not isinstance(t, str): raise Malo("«%s» tiene que ser un texto" % k)
    if t != unicodedata.normalize("NFC", t) or t != t.strip() or "  " in t: raise Malo("«%s» trae espacios de más o letras raras" % k)
    if not mini <= len(t) <= maxi: raise Malo("«%s» debe tener entre %d y %d letras, y tiene %d" % (k, mini, maxi, len(t)))
    if not TEXTO.match(t): raise Malo("«%s» trae símbolos que no se usan: solo letras, números y puntuación normal, en una línea" % k)
    if CONTACTO.search(t): raise Malo("«%s» no puede llevar enlaces, páginas ni teléfonos" % k)
    p = " %s " % pelado(t)
    for m in marcas():
        if " %s " % m in p: raise Malo("«%s» nombra una marca de verdad (%s). Invéntese una" % (k, m))
    return t


def comunes(d):
    if d["permiso"] != PERMISO: raise Malo('«permiso» debe decir "%s": quiere decir que leyó y acepta PERMISO.md para este aporte' % PERMISO)
    texto(d, "hecho_con", 2, 80)


# ---------- cada clase ----------

def imagen(b):
    """el PNG, pedazo por pedazo: del tamaño justo, sin transparencia y sin nada escondido"""
    if len(b) > PESO: raise Malo("pesa más de %d KB" % (PESO // 1000))
    if b[:8] != b"\x89PNG\r\n\x1a\n": raise Malo("no es un PNG")
    i, datos, orden = 8, [], []
    while i < len(b):
        if i + 12 > len(b): raise Malo("el PNG está cortado")
        n = int.from_bytes(b[i:i + 4], "big"); c = b[i + 4:i + 8]; z = b[i + 8:i + 8 + n]
        if i + 12 + n > len(b): raise Malo("el PNG está cortado")
        if zlib.crc32(c + z) != int.from_bytes(b[i + 8 + n:i + 12 + n], "big"): raise Malo("el PNG está dañado")
        if c not in (b"IHDR", b"IDAT", b"IEND"): raise Malo("el PNG trae información de más. Páselo por herramientas/limpia.py")
        orden.append(c); i += 12 + n
        if c == b"IHDR":
            if n != 13: raise Malo("el PNG está dañado")
            w, h = int.from_bytes(z[:4], "big"), int.from_bytes(z[4:8], "big")
            if (w, h) != (ANCHO, ALTO): raise Malo("mide %d x %d y debe medir %d x %d" % (w, h, ANCHO, ALTO))
            if tuple(z[8:]) != (8, 2, 0, 0, 0): raise Malo("debe ser RGB de 8 bits, sin transparencia. Páselo por herramientas/limpia.py")
        elif c == b"IDAT": datos.append(z)
        elif i != len(b) or n: raise Malo("hay algo escondido después del final de la imagen")
    if len(orden) < 3 or orden[0] != b"IHDR" or orden[-1] != b"IEND" or orden.count(b"IHDR") != 1 or orden.count(b"IEND") != 1: raise Malo("el PNG está dañado")
    toca = (1 + ANCHO * 3) * ALTO; d = zlib.decompressobj()
    try: r = d.decompress(b"".join(datos), toca + 1)
    except zlib.error: raise Malo("el PNG está dañado")
    if len(r) != toca or not d.eof or d.unused_data: raise Malo("la imagen no trae los puntos que dice")
    if any(r[k * (1 + ANCHO * 3)] > 4 for k in range(ALTO)): raise Malo("el PNG está dañado")


def aviso(d):
    comunes(d); texto(d, "negocio", 3, 40); texto(d, "todo_lo_que_dice", 3, 160); texto(d, "chiste", 5, 160)


def ruta(d):
    comunes(d); texto(d, "nombre", 3, 28); texto(d, "por_que_es_buena", 10, 200)
    if d["vehiculo"] not in VEHICULOS: raise Malo("«vehiculo» debe ser uno de estos: " + ", ".join(VEHICULOS))
    P = d["puntos"]
    if not isinstance(P, list) or not 5 <= len(P) <= 80: raise Malo("«puntos» debe traer entre 5 y 80 puntos")
    for p in P:
        if not isinstance(p, list) or len(p) != 2 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in p): raise Malo("cada punto es [latitud, longitud]")
        if not (ZONA[0] <= p[0] <= ZONA[1] and ZONA[2] <= p[1] <= ZONA[3]): raise Malo("hay un punto por fuera del mapa: entre Envigado y San Diego, y Las Palmas. ¿Latitud y longitud al revés?")
    L = [math.hypot((a[0] - b[0]) * 110574, (a[1] - b[1]) * 110660) for a, b in zip(P, P[1:])]
    if min(L) < 5 or max(L) > 450: raise Malo("entre un punto y el siguiente debe haber entre 5 y 450 metros")
    if not 800 <= sum(L) <= 14000: raise Malo("la ruta mide %.1f km y debe medir entre 0,8 y 14" % (sum(L) / 1000))


def frase(d):
    comunes(d); texto(d, "dice", 3, 70)
    if d["cuando"] not in SITUACIONES: raise Malo("«cuando» debe ser uno de estos: " + ", ".join(SITUACIONES))


def builder(d, usuario):
    if d["usuario"] != usuario: raise Malo("«usuario» debe ser %s, el de quien manda el aporte" % usuario)
    texto(d, "apodo", 2, 18)
    if d["soy_mayor_de_edad"] is not True: raise Malo("solo para mayores de 18: «soy_mayor_de_edad» debe ser true")
    if d["permiso"] != PERMISO: raise Malo('«permiso» debe decir "%s"' % PERMISO)


CAMPOS = dict(avisos=(aviso, ("negocio", "todo_lo_que_dice", "chiste", "hecho_con", "permiso")),
              rutas=(ruta, ("nombre", "vehiculo", "por_que_es_buena", "puntos", "hecho_con", "permiso")),
              frases=(frase, ("dice", "cuando", "hecho_con", "permiso")))


# ---------- qué trae ----------

def de_git(base, head):
    """{archivo: contenido o lo que tenga de malo}. Se lee del historial: nada se copia al disco"""
    for x in (base, head):
        if not re.fullmatch(r"[0-9a-f]{40}", x): raise SystemExit("base y head son commits completos")
    junta = git("merge-base", base, head).decode().strip(); r = {}
    p = git("diff", "--raw", "-z", "--no-renames", "--no-abbrev", junta, head).split(b"\0")
    for a, n in zip(p[0::2], p[1::2]):
        _, modo, _, sha, que = a.decode().split(" "); n = n.decode("utf-8", "replace")
        if que == "D": r[n] = Malo("se borra un archivo. Eso se pide aparte, en un «issue»")
        elif modo != "100644": r[n] = Malo("no es un archivo normal")
        elif int(git("cat-file", "-s", sha)) > PESO: r[n] = Malo("pesa más de %d KB" % (PESO // 1000))
        else: r[n] = git("cat-file", "blob", sha)
    return r


def de_disco(usuario):
    r = {}
    for c in [os.path.join("builders", usuario + ".json")] + [os.path.join(k, usuario, x) for k in CLASES if os.path.isdir(os.path.join(AQUI, k, usuario)) for x in sorted(os.listdir(os.path.join(AQUI, k, usuario)))]:
        f = os.path.join(AQUI, c)
        if not os.path.lexists(f): continue
        s = os.lstat(f)
        if not stat.S_ISREG(s.st_mode): r[c] = Malo("no es un archivo normal")
        elif s.st_size > PESO: r[c] = Malo("pesa más de %d KB" % (PESO // 1000))
        else:
            with open(f, "rb") as h: r[c] = h.read()
    return r


def revisa(A, usuario, ya_esta, uno=True):
    """los problemas, como lista de (archivo, qué tiene)"""
    mal, aportes = [], set(); u = re.escape(usuario)
    for n in sorted(A):
        corto = ascii(n)[1:-1][:90]
        try:
            if isinstance(A[n], Malo): raise A[n]
            if n == "builders/%s.json" % usuario: builder(lee_json(A[n], ("usuario", "apodo", "soy_mayor_de_edad", "permiso")), usuario); continue
            m = re.fullmatch(r"(avisos|rutas|frases)/%s/([a-z0-9-]{3,40})\.(json|png)" % u, n)
            if not m or not NOMBRE.match(m[2]): raise Malo("ese archivo no va ahí. Lo suyo va en builders/%s.json y en avisos/%s/, rutas/%s/ o frases/%s/, con el nombre en minúsculas y sin tildes" % ((usuario,) * 4))
            if m[3] == "png" and m[1] != "avisos": raise Malo("las imágenes solo van en avisos")
            aportes.add((m[1], m[2]))
            if m[3] == "png": imagen(A[n])
            else: f, c = CAMPOS[m[1]]; f(lee_json(A[n], c))
        except Malo as e: mal.append((corto, str(e)))
    for c, x in sorted(aportes):
        if c != "avisos": continue
        for e in ("json", "png"):
            f = "avisos/%s/%s.%s" % (usuario, x, e)
            if f not in A and not ya_esta(f): mal.append((f, "falta: un aviso son dos archivos con el mismo nombre, .png y .json"))
    if "builders/%s.json" % usuario not in A and not ya_esta("builders/%s.json" % usuario): mal.append(("builders/%s.json" % usuario, "falta: es donde dice su apodo y acepta el permiso"))
    if not aportes: mal.append(("-", "no hay ningún aporte"))
    if uno and len(aportes) > 1: mal.append(("-", "trae %d aportes. Mande uno por vez: así cada uno le cuenta para su grado" % len(aportes)))
    return mal, sorted(aportes)


def main():
    p = argparse.ArgumentParser(description="Revisa un aporte a Metrallo City"); p.add_argument("--usuario", required=True); p.add_argument("--base"); p.add_argument("--head"); a = p.parse_args(); usuario = a.usuario.lower()
    if not USUARIO.match(usuario): raise SystemExit("ese no es un usuario de GitHub")
    if bool(a.base) != bool(a.head): raise SystemExit("van los dos: --base y --head")
    if a.base:
        A = de_git(a.base, a.head); esta = set(git("ls-tree", "-r", "-z", "--name-only", a.base).decode("utf-8", "replace").split("\0"))
        if len(A) > 3: print("MAL  trae %d archivos. Un aporte son tres como mucho" % len(A)); return 1
    else: A = de_disco(usuario); esta = set()
    mal, ap = revisa(A, usuario, esta.__contains__, uno=bool(a.base))
    for n, q in mal: print("MAL  %s: %s" % (n, q))
    if not mal: print("BIEN  " + ", ".join("%s/%s" % x for x in ap) + ". Ahora lo mira una persona")
    return int(bool(mal))


if __name__ == "__main__": sys.exit(main())
