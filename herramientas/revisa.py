#!/usr/bin/env python3
"""Revisa un aporte a Metrallo City. No instala nada ni ejecuta nada de lo que revisa: solo lo lee.

  python3 herramientas/revisa.py --usuario SU_USUARIO        lo suyo, como está en su computador
  python3 herramientas/revisa.py --usuario X --base A --head B      lo que cambia entre dos commits (así revisa GitHub)

Termina en 0 si todo está bien, y en 1 si hay algo por arreglar. Lo que sale con «OJO» no frena: lo mira una persona."""
import argparse, hashlib, json, math, os, re, stat, subprocess, sys, unicodedata, zlib

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PERMISO = "v1"
CLASES = ("avisos", "rutas", "frases")
SITUACIONES = ("choque", "casi_choca", "saludo", "le_roban_la_moto", "gana_la_carrera", "pierde_la_carrera", "trancon", "aguacero")
VEHICULOS = ("moto", "carro", "los_dos")
ANCHO, ALTO, PESO = 1024, 512, 1_600_000
PESO_JSON, COMMITS = 8192, 20
ZONA = (6.155, 6.245, -75.612, -75.500)          # sur, norte, oeste, este: de Envigado a San Diego, y Las Palmas
MODOS = ("100644", "100755")
BASURA = (".DS_Store", "Thumbs.db")              # los crea el computador solo
RESERVADOS = ("samuelfranco", "metrallo", "builder", "admin", "oficial", "moderador")
LIMPIA = "Rehaga la rama con un solo commit limpio, arrancando de la última main"
NOMBRE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")
USUARIO = re.compile(r"[a-z0-9][a-z0-9-]{0,38}\Z")      # las cuentas viejas pueden terminar en guion o traer dos seguidos
TEXTO = re.compile(r"[0-9A-Za-zÁÉÍÓÚÜÑáéíóúüñ .,;:¡!¿?'\"()%$&+/#°…—-]+\Z")
CONTACTO = re.compile(r"https?|www\.|\b[a-z0-9-]+\.(?:com|co|net|org|city|app|io|gg|me|ly|ee|xyz|tk|shop|store|link)\b|\b[a-z0-9-]+\.[a-z]{2,}/|(?<!\d)(?:57\D?)?(?:3\d\d|60\d)(?:[ .,/-]?\d){7}(?!\d)", re.I)
OJOS = []          # lo que hay que mirar del archivo que se está leyendo


class Malo(Exception):
    pass


def git(*a):
    return subprocess.run(("git", "-C", AQUI, "--no-replace-objects") + a, check=True, capture_output=True).stdout


# ---------- leer, sin confiar ----------

def estricto(pares):
    d = {}
    for k, v in pares:
        if k in d: raise Malo("hay un campo repetido")
        d[k] = v
    return d


def nada(x):
    raise Malo("hay un número que no sirve: %s" % x)


def lee_json(b, campos):
    if len(b) > PESO_JSON: raise Malo("pesa más de %d KB" % (PESO_JSON // 1024))
    try: d = json.loads(b.decode("utf-8-sig"), object_pairs_hook=estricto, parse_constant=nada)
    except UnicodeDecodeError: raise Malo("no está en UTF-8")
    except (ValueError, RecursionError): raise Malo("no es un JSON válido")
    if not isinstance(d, dict): raise Malo("tiene que ser un objeto, entre llaves")
    faltan, sobran = sorted(set(campos) - set(d)), sorted(set(d) - set(campos))
    if faltan: raise Malo("faltan campos: " + ", ".join(faltan))
    if sobran: raise Malo("sobran campos: %d. Solo van estos: %s" % (len(sobran), ", ".join(campos)))
    return d


def marcas():
    """(las que se rechazan, las que además son palabras comunes)"""
    listas, k = ([], []), 0
    with open(os.path.join(AQUI, "herramientas", "marcas.txt"), encoding="utf-8-sig") as f:
        for x in f.read().split("\n"):
            x = x.strip()
            if x == "[ojo]": k = 1
            elif x and not x.startswith("#"): listas[k].append(pelado(x))
    return listas


def pelado(t):
    t = unicodedata.normalize("NFD", t.lower()); return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in t if not unicodedata.combining(c))))


def nombra(palabras, marca):
    """si la marca sale: junta, separada o en plural. Las muy cortas solo se buscan en una palabra, para no ver marcas donde no hay"""
    m = marca.replace(" ", ""); formas = (m, m + "s", m + "es")
    return any("".join(palabras[i:i + k]) in formas for k in range(1, 4 if len(m) >= 5 else 2) for i in range(len(palabras) - k + 1))


def texto(d, k, mini, maxi, contacto=True):
    t = d[k]
    if not isinstance(t, str): raise Malo("«%s» tiene que ser un texto" % k)
    if t != unicodedata.normalize("NFC", t) or t != t.strip() or "  " in t: raise Malo("«%s» trae espacios de más o letras raras" % k)
    if not mini <= len(t) <= maxi: raise Malo("«%s» debe tener entre %d y %d letras, y tiene %d" % (k, mini, maxi, len(t)))
    if not TEXTO.match(t): raise Malo("«%s» trae símbolos que no se usan: solo letras, números y puntuación normal, en una línea" % k)
    if contacto and CONTACTO.search(t): raise Malo("«%s» no puede llevar enlaces, páginas ni teléfonos" % k)
    p = pelado(t).split(); no, ojo = marcas()
    for m in no:
        if nombra(p, m): raise Malo("«%s» nombra una marca de verdad (%s). Invéntese una" % (k, m))
    for m in ojo:
        if nombra(p, m): OJOS.append("«%s» dice «%s», que también es una marca. Lo decide la persona que revisa" % (k, m))
    return t


def comunes(d):
    if d["permiso"] != PERMISO: raise Malo('«permiso» debe decir "%s": quiere decir que leyó y acepta PERMISO.md para este aporte' % PERMISO)
    texto(d, "hecho_con", 2, 80, contacto=False)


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


def que_es(n, usuario):
    """(clase, nombre, extensión) del archivo, si es de los que esa persona puede mandar"""
    if n == "builders/%s.json" % usuario: return ("builders", usuario, "json")
    m = re.fullmatch(r"(avisos|rutas|frases)/%s/([a-z0-9-]{3,40})\.(json|png)" % re.escape(usuario), n)
    if not m or not NOMBRE.match(m[2]): raise Malo("ese archivo no va ahí. Lo suyo va en builders/%s.json y en avisos/%s/, rutas/%s/ o frases/%s/, con el nombre en minúsculas y sin tildes" % ((usuario,) * 4))
    if m[3] == "png" and m[1] != "avisos": raise Malo("las imágenes solo van en avisos")
    return m.groups()


def mira(q, x, usuario):
    """el contenido de un archivo, según lo que sea"""
    clase, _, ext = q
    if clase == "builders": builder(lee_json(x, ("usuario", "apodo", "soy_mayor_de_edad", "permiso")), usuario)
    elif ext == "png": imagen(x)
    else: f, c = CAMPOS[clase]; f(lee_json(x, c))


# ---------- que no esté repetido ----------

def blob(x):
    return hashlib.sha1(b"blob %d\0" % len(x) + x).hexdigest()


def blobs(shas):
    """el contenido de cada uno, de a uno, con un solo git y sin cargarlos todos en memoria"""
    p = subprocess.Popen(("git", "-C", AQUI, "--no-replace-objects", "cat-file", "--batch"), stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        for s in shas:
            p.stdin.write(s.encode() + b"\n"); p.stdin.flush()
            n = int(p.stdout.readline().split()[2])
            yield p.stdout.read(n + 1)[:-1]
    finally: p.stdin.close(); p.stdout.close(); p.wait()


def idat(b):
    """lo comprimido de un PNG, pegado"""
    i, z = 8, []
    while i + 12 <= len(b):
        n = int.from_bytes(b[i:i + 4], "big")
        if b[i + 4:i + 8] == b"IDAT": z.append(b[i + 8:i + 8 + n])
        i += 12 + n
    return b"".join(z)


def infla(z):
    return zlib.decompressobj().decompress(z, (1 + ANCHO * 3) * ALTO + 1)


def lo_que_vale(clase, b):
    """lo que no se puede repetir: el apodo, la frase o los puntos. None si no se puede leer"""
    try:
        d = json.loads(b.decode("utf-8-sig"))
        if clase == "builders": return pelado(d["apodo"])
        if clase == "frases": return pelado(d["dice"])
        return [(round(a, 5), round(o, 5)) for a, o in d["puntos"]]
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError): return None


YA = dict(builders="ese apodo ya lo tiene otra persona. Escoja otro", frases="esa frase ya está. Invéntese otra",
          rutas="esos puntos ya están en otra ruta. Haga una distinta", avisos="esa imagen ya está en otro aviso. Haga una distinta")


def repetido(n, q, x, base):
    """que no sea igual a algo que ya está en la base, de quien sea"""
    clase, _, ext = q
    if clase == "avisos" and ext == "json": return
    mio = None if ext == "png" else lo_que_vale(clase, x)
    if clase == "builders":
        if n in base and any(lo_que_vale(clase, b) == mio for b in blobs([base[n]])): return        # su apodo de siempre
        if any(r in mio.replace(" ", "") for r in RESERVADOS): raise Malo("ese apodo está reservado. Escoja otro")
    otros = [s for f, s in sorted(base.items()) if f != n and f.startswith(clase + "/") and f.endswith("." + ext)]
    if blob(x) in otros: raise Malo(YA[clase])          # el mismo archivo: no hay que abrir nada
    if ext != "png":
        if any(lo_que_vale(clase, b) == mio for b in blobs(otros)): raise Malo(YA[clase])
        return
    # Comparar punto por punto contra miles de imágenes no cabe en el tiempo. Se compara lo que hay antes de
    # comprimir: sus últimos 4 bytes lo resumen (Adler-32), y solo si coinciden se abre la imagen.
    z = idat(x)
    for b in blobs(otros):
        o = idat(b)
        if o[-4:] == z[-4:] and infla(o) == infla(z): raise Malo(YA[clase])


# ---------- qué trae ----------

def arbol(commit):
    """{archivo: blob}"""
    r = {}
    for linea in git("ls-tree", "-r", "-z", commit).split(b"\0"):
        if linea: meta, n = linea.split(b"\t", 1); r[n.decode("utf-8", "replace")] = meta.split()[2].decode()
    return r


def cambios(*commits):
    """[(archivo, modo, blob)] de lo que cambia. Con un commit solo, frente a sus padres: en una unión, lo que no salió de ninguno"""
    p = git("diff-tree", "-r", "-z", "--root", "-c", "--no-commit-id", "--no-renames", "--no-abbrev", *commits).split(b"\0")
    r = []
    for a, n in zip(p[0::2], p[1::2]):
        padres = len(a) - len(a.lstrip(b":")); x = a.decode().lstrip(":").split(" ")
        r.append((n.decode("utf-8", "replace"), x[padres], x[2 * padres + 1]))
    return r


def trae(modo, sha):
    """el contenido, o lo que tenga de malo. Se lee del historial: nada se copia al disco"""
    if modo == "000000": return Malo("se borra un archivo. Eso se pide aparte, en un «issue»")
    if modo not in MODOS: return Malo("no es un archivo normal")
    if int(git("cat-file", "-s", sha)) > PESO: return Malo("pesa más de %d KB" % (PESO // 1000))
    return git("cat-file", "blob", sha)


def historia(base, head, usuario, antes, final):
    """cada commit del aporte, no solo el resultado: lo que pase por el historial también queda"""
    todos = git("rev-list", "%s..%s" % (base, head)).decode().split()
    if len(todos) > COMMITS: return [("-", "trae %d commits. %s" % (len(todos), LIMPIA))]
    mal, visto = [], set(final)          # lo que quedó en el resultado ya se revisó
    for c in todos:
        toca = cambios(c)
        if len(toca) > COMMITS: mal.append(("-", "el commit %s toca %d archivos" % (c[:7], len(toca)))); continue
        for n, modo, sha in toca:
            if (n, modo, sha) in visto: continue
            visto.add((n, modo, sha))
            try:
                q = que_es(n, usuario)
                if modo == "000000":          # borrar un borrador propio está bien; algo ya aceptado, no
                    if n in antes: raise Malo("se borra algo ya aceptado")
                    continue
                x = trae(modo, sha)
                if isinstance(x, Malo): raise x
                mira(q, x, usuario)
            except Malo as e: mal.append((ascii(n)[1:-1][:90], "en el commit %s: %s" % (c[:7], e)))
    if mal: mal.append(("-", "el historial trae algo que no va. " + LIMPIA))
    return mal


def main_conocida():
    """(la última main que se conoce aquí, si la rama está atrasada). No sale a internet"""
    try:
        refs, f = [], os.path.join(AQUI, git("rev-parse", "--git-path", "FETCH_HEAD").decode().strip())
        if os.path.isfile(f):
            with open(f, encoding="utf-8", errors="replace") as h: refs = [x.split("\t")[0] for x in h if "branch 'main' of " in x]
        hay = {}
        for grupo in (refs + ["refs/remotes/upstream/main", "refs/remotes/origin/main"], ["refs/heads/main"]):
            for r in grupo:
                try: fecha, c = git("log", "-1", "--format=%ct %H", r, "--").decode().split(); hay[c] = int(fecha)
                except (subprocess.CalledProcessError, ValueError): pass
            if hay: break
        if not hay: return None, False
        ultima = max(hay, key=hay.get)
        return ultima, git("rev-list", "--count", "HEAD.." + ultima).strip() != b"0"
    except (OSError, subprocess.CalledProcessError): return None, False


def otros_tocados(A):
    try: p = git("--no-optional-locks", "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all").split(b"\0")
    except (OSError, subprocess.CalledProcessError): return []
    return [n for n in (x[3:].decode("utf-8", "replace") for x in p if x) if n not in A and os.path.basename(n) not in BASURA]


def de_disco(usuario, base):
    """lo de esa persona que no esté ya aceptado tal cual"""
    r, nombres = {}, ["builders/%s.json" % usuario]
    for k in CLASES:
        d = os.path.join(AQUI, k, usuario)
        if os.path.isdir(d): nombres += ["%s/%s/%s" % (k, usuario, x) for x in sorted(os.listdir(d)) if x not in BASURA]
    for c in nombres:
        f = os.path.join(AQUI, *c.split("/"))
        if not os.path.lexists(f): continue
        s = os.lstat(f)
        if not stat.S_ISREG(s.st_mode): r[c] = Malo("no es un archivo normal")
        elif s.st_size > PESO: r[c] = Malo("pesa más de %d KB" % (PESO // 1000))
        else:
            with open(f, "rb") as h: x = h.read()
            igual = (blob(x), blob(x.replace(b"\r\n", b"\n"))) if c.endswith(".json") else (blob(x),)      # Windows cambia los saltos de línea
            if base.get(c) not in igual: r[c] = x
    return r


def revisa(A, usuario, base, uno=True):
    """(problemas, cosas para mirar, aportes)"""
    mal, ojos, aportes = [], [], set()
    for n in sorted(A):
        corto = ascii(n)[1:-1][:90]; del OJOS[:]
        try:
            if isinstance(A[n], Malo): raise A[n]
            q = que_es(n, usuario)
            if q[0] != "builders": aportes.add(q[:2])
            mira(q, A[n], usuario)
            repetido(n, q, A[n], base)
        except Malo as e: mal.append((corto, str(e)))
        if n in base: ojos.append("cambia algo ya aceptado: " + corto)
        ojos += ["%s: %s" % (corto, t) for t in OJOS]
    mio = "builders/%s.json" % usuario
    for c, x in sorted(aportes):
        if c != "avisos": continue
        for e in ("json", "png"):
            f = "avisos/%s/%s.%s" % (usuario, x, e)
            if f not in A and f not in base: mal.append((f, "falta: un aviso son dos archivos con el mismo nombre, .png y .json"))
    if mio not in A and mio not in base: mal.append((mio, "falta: es donde dice su apodo y acepta el permiso"))
    if not aportes and not (list(A) == [mio] and mio in base): mal.append(("-", "no hay ningún aporte"))
    if uno and len(aportes) > 1: mal.append(("-", "trae %d aportes. Mande uno por vez: así cada uno le cuenta para su grado" % len(aportes)))
    return mal, ojos, sorted(aportes)


def main():
    p = argparse.ArgumentParser(description="Revisa un aporte a Metrallo City"); p.add_argument("--usuario", required=True); p.add_argument("--base"); p.add_argument("--head"); a = p.parse_args(); usuario = a.usuario.lower()
    if not USUARIO.match(usuario): raise SystemExit("ese no es un usuario de GitHub")
    if bool(a.base) != bool(a.head): raise SystemExit("van los dos: --base y --head")
    antes_de_todo = []
    if a.base:
        for x in (a.base, a.head):
            if not re.fullmatch(r"[0-9a-f]{40}", x): raise SystemExit("base y head son commits completos")
        junta = subprocess.run(("git", "-C", AQUI, "--no-replace-objects", "merge-base", a.base, a.head), capture_output=True)
        if junta.returncode == 1: print("MAL  -: su rama no sale de la main de este repo (las dos historias no tienen parentesco). " + LIMPIA); return 1
        if junta.returncode: raise SystemExit("no encuentro esos commits. ¿Ya trajo la rama con git fetch?")
        base = arbol(a.base); final = cambios(junta.stdout.decode().strip(), a.head)
        if len(final) > 3: print("MAL  trae %d archivos. Un aporte son tres como mucho" % len(final)); return 1
        A = {n: trae(modo, sha) for n, modo, sha in final}
    else:
        ultima, atrasada = main_conocida(); base = arbol(ultima) if ultima else {}
        A = de_disco(usuario, base)
        if not ultima: antes_de_todo.append("no encuentro la main: no revisé si está repetido")
        if atrasada: antes_de_todo.append("su rama está atrasada frente a la última main que conozco. Arranque de la última, como dice AGENTS.md")
        otros = otros_tocados(A)
        if otros: antes_de_todo.append("hay otros archivos tocados, que no van en el aporte (%d): %s. No los suba" % (len(otros), ", ".join(ascii(n)[1:-1][:90] for n in otros[:5])))
    mal, ojos, ap = revisa(A, usuario, base, uno=bool(a.base))
    if a.base: mal += historia(a.base, a.head, usuario, base, final)
    for n, q in mal: print("MAL  %s: %s" % (n, q))
    for q in antes_de_todo + ojos: print("OJO  " + q)
    if not mal: print("BIEN  " + (", ".join("%s/%s" % x for x in ap) if ap else "cambio de apodo: no suma para el grado") + ". Ahora lo mira una persona")
    return int(bool(mal))


if __name__ == "__main__": sys.exit(main())
