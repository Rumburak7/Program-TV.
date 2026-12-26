# Program TV - autor Adam Bryks 2026
# Uruchamia go GitHub (Actions). Pobiera program TV i zapisuje maly plik program.json.
import gzip, io, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

ZRODLA = [
    ("epgshare01", "https://epgshare01.online/epgshare01/epg_ripper_DE1.xml.gz"),
    ("open-epg", "https://www.open-epg.com/files/germany.xml.gz"),
]

# nazwa na stronie | grupa | nazwy, pod jakimi kanal wystepuje w zrodlach
KANALY = [
    ("Das Erste", "Publiczne", ["Das Erste"]),
    ("ZDF", "Publiczne", ["ZDF"]),
    ("RTL", "RTL", ["RTL"]),
    ("SAT.1", "ProSieben/SAT.1", ["SAT.1"]),
    ("ProSieben", "ProSieben/SAT.1", ["ProSieben"]),
    ("VOX", "RTL", ["VOX"]),
    ("kabel eins", "ProSieben/SAT.1", ["kabel eins"]),
    ("RTLZWEI", "RTL", ["RTLZWEI"]),
    ("SWR", "Regionalne", ["SWR/SR", "SWR BW", "SWR RLP"]),
    ("3sat", "Publiczne", ["3sat"]),
    ("ARTE", "Publiczne", ["ARTE"]),
    ("ZDFneo", "Publiczne", ["ZDFneo"]),
    ("ZDFinfo", "Publiczne", ["ZDFinfo"]),
    ("ONE", "Publiczne", ["ONE"]),
    ("PHOENIX", "Publiczne", ["PHOENIX"]),
    ("tagesschau24", "Publiczne", ["tagesschau24"]),
    ("ARD alpha", "Publiczne", ["ARD alpha"]),
    ("Tele 5", "Filmy i dokumenty", ["Tele 5"]),
    ("NITRO", "RTL", ["NITRO"]),
    ("RTLup", "RTL", ["RTLup"]),
    ("VOXup", "RTL", ["VOXup"]),
    ("SUPER RTL", "RTL", ["SUPER RTL", "SUPER RTL RTL Super"]),
    ("sixx", "ProSieben/SAT.1", ["sixx"]),
    ("SAT.1 Gold", "ProSieben/SAT.1", ["SAT.1 Gold"]),
    ("ProSieben MAXX", "ProSieben/SAT.1", ["ProSieben MAXX"]),
    ("kabel eins Doku", "ProSieben/SAT.1", ["kabel eins Doku"]),
    ("DMAX", "Filmy i dokumenty", ["DMAX"]),
    ("TLC", "Filmy i dokumenty", ["TLC"]),
    ("ntv", "Wiadomości", ["ntv"]),
    ("WELT", "Wiadomości", ["WELT"]),
    ("N24 DOKU", "Filmy i dokumenty", ["N24 DOKU"]),
    ("Welt der Wunder", "Filmy i dokumenty", ["Welt der Wunder TV"]),
    ("DF1", "Filmy i dokumenty", ["DF1"]),
    ("Comedy Central", "Filmy i dokumenty", ["Comedy Central"]),
    ("SPORT1", "Sport", ["SPORT1"]),
    ("Eurosport 1", "Sport", ["Eurosport 1"]),
    ("BR", "Regionalne", ["BR", "BR Fernsehen Sued"]),
    ("HR", "Regionalne", ["HR", "hr fernsehen"]),
    ("WDR", "Regionalne", ["WDR", "WDR Fernsehen"]),
    ("NDR", "Regionalne", ["NDR", "NDR Niedersachsen"]),
    ("MDR", "Regionalne", ["MDR", "MDR Sachsen"]),
    ("RBB", "Regionalne", ["RBB", "Rbb Berlin"]),
    ("KiKA", "Dla dzieci", ["KiKA"]),
    ("Disney Channel", "Dla dzieci", ["Disney Channel", "Disney TV"]),
    ("nick", "Dla dzieci", ["nick", "Nickelodeon"]),
    ("TOGGO plus", "Dla dzieci", ["TOGGO plus"]),
]
DNI_NAPRZOD = 7
PLIK = "program.json"


def klucz(s):
    s = re.sub(r"\.de$", "", s.strip(), flags=re.I).lower()
    return re.sub(r"[^a-z0-9]", "", s)


def czas(s):
    """'20261226201500 +0100' -> minuty od 1970 (UTC)"""
    m = re.match(r"(\d{12})(?:\d\d)?\s*([+-])?(\d\d)?:?(\d\d)?", s or "")
    if not m:
        return None
    t = datetime.strptime(m[1], "%Y%m%d%H%M").replace(tzinfo=timezone.utc)
    if m[2] and m[3]:
        d = timedelta(hours=int(m[3]), minutes=int(m[4] or 0))
        t = t - d if m[2] == "+" else t + d
    return int(t.timestamp() // 60)


def pobierz(url):
    for proba in range(3):
        try:
            r = urllib.request.Request(url, headers={
                "User-Agent": "Mozilla/5.0 (compatible; Program-TV; +https://github.com/rumburak7)"})
            with urllib.request.urlopen(r, timeout=120) as f:
                d = f.read()
            return gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d
        except Exception as e:
            print("  proba", proba + 1, "nieudana:", e)
            if proba < 2:
                time.sleep(float(os.environ.get("PRZERWA", "20")))
    return None


def czytaj(dane, od, do):
    """-> {klucz kanalu: [[start, koniec, tytul], ...]}"""
    szukane = {klucz(n) for _, _, nn in KANALY for n in nn}
    nazwy, wynik = {}, {}
    for _, el in ET.iterparse(io.BytesIO(dane)):
        if el.tag == "channel":
            kid = el.get("id", "")
            kk = [klucz(kid)] + [klucz(x.text or "") for x in el.findall("display-name")]
            nazwy[kid] = next((k for k in kk if k in szukane), None)
            el.clear()
        elif el.tag == "programme":
            kid = el.get("channel", "")
            k = nazwy.get(kid) or klucz(kid)
            a, b = czas(el.get("start")), czas(el.get("stop"))
            tyt = " ".join((el.findtext("title") or "").split())
            if k in szukane and a and tyt and a < do and (b or a + 60) > od:
                wynik.setdefault((k, kid), []).append([a, b or 0, tyt])
            el.clear()
    # gdy dwa wpisy pasuja do jednego kanalu, bierzemy pelniejszy
    gotowe = {}
    for (k, _), lista in wynik.items():
        lista = porzadek(lista)
        if len(lista) > len(gotowe.get(k, [])):
            gotowe[k] = lista
    return gotowe


def porzadek(lista):
    lista.sort()
    czyste = []
    for p in lista:
        if czyste and czyste[-1][0] == p[0]:
            continue
        czyste.append(p)
    for i, p in enumerate(czyste):
        nast = czyste[i + 1][0] if i + 1 < len(czyste) else None
        if p[1] <= p[0]:
            p[1] = min(nast or p[0] + 60, p[0] + 240)
        if nast and p[1] > nast:
            p[1] = nast
    return czyste


def pokrycie(lista, od, do):
    return sum(max(0, min(b, do) - max(a, od)) for a, b, _ in lista)


def main():
    teraz = int(time.time() // 60)
    od, do = teraz - 24 * 60, teraz + DNI_NAPRZOD * 24 * 60
    zrodla = []
    for nazwa, url in ZRODLA:
        print("Pobieram:", nazwa)
        dane = pobierz(url)
        if not dane:
            continue
        try:
            z = czytaj(dane, od, do)
            print("  kanalow:", len(z))
            zrodla.append((nazwa, z))
        except ET.ParseError as e:
            print("  plik uszkodzony:", e)

    wynik, pelne = [], 0
    for nazwa, grupa, nn in KANALY:
        naj, naj_p, skad = [], 0, "-"
        for zn, z in zrodla:
            lista = next((z[klucz(n)] for n in nn if z.get(klucz(n))), [])
            p = pokrycie(lista, teraz, teraz + 3 * 24 * 60)
            if p > naj_p * 1.15:  # drugie zrodlo tylko, gdy wyraznie lepsze
                naj, naj_p, skad = lista, p, zn
        pelne += bool(naj)
        print(f"{nazwa:18} {len(naj):4} audycji  {skad}")
        wynik.append({"n": nazwa, "g": grupa, "p": naj})

    if pelne < 10:
        print("::error::Za malo danych - zostaje stary program.json")
        sys.exit(1)
    with open(PLIK, "w", encoding="utf-8") as f:
        json.dump({"zapis": teraz, "kanaly": wynik}, f, ensure_ascii=False, separators=(",", ":"))
    print("Gotowe:", pelne, "z", len(KANALY), "kanalow")


if __name__ == "__main__":
    main()
