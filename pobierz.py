# Program TV - autor Adam Bryks 2026
# Uruchamia go GitHub (Actions). Pobiera program TV i zapisuje maly plik program.json.
import gzip, io, json, os, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

ZRODLA = [
    ("DE", "epgshare01", "https://epgshare01.online/epgshare01/epg_ripper_DE1.xml.gz"),
    ("DE", "open-epg", "https://www.open-epg.com/files/germany.xml.gz"),
    ("PL", "epgshare01", "https://epgshare01.online/epgshare01/epg_ripper_PL1.xml.gz"),
    ("PL", "open-epg", "https://www.open-epg.com/files/poland.xml.gz"),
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
KANALY_PL = [
    ("TVP HD", "TVP", ["TVP HD"]),
    ("TVP 1", "TVP", ["TVP 1 HD", "TVP 1"]),
    ("TVP 2", "TVP", ["TVP 2 HD", "TVP 2"]),
    ("TVP 3 Warszawa", "TVP", ["TVP 3 Warszawa", "TVP 3"]),
    ("TVP Info", "TVP", ["TVP Info HD", "TVP Info"]),
    ("TV4", "Polsat", ["TV 4 HD", "TV 4"]),
    ("TV6", "Polsat", ["TV 6 HD", "TV 6"]),
    ("TVS", "Inne polskie", ["TVS HD", "TVS"]),
    ("TV Puls", "Inne polskie", ["TV Puls HD", "TV Puls"]),
    ("Polsat", "Polsat", ["Polsat HD", "Polsat"]),
    ("Polsat 2", "Polsat", ["Polsat 2 HD", "Polsat 2"]),
    ("Polsat News 2", "Polsat", ["Polsat News 2 HD", "Polsat News 2"]),
    ("Polsat Sport 1", "Polsat", ["Polsat Sport 1"]),
    ("Polsat Sport 2", "Polsat", ["Polsat Sport 2"]),
    ("Nickelodeon", "Inne polskie", ["Nickelodeon"]),
    ("AXN", "Inne polskie", ["AXN HD", "AXN"]),
    ("AXN Spin", "Inne polskie", ["AXN Spin HD", "AXN Spin"]),
    ("TVN", "TVN", ["TVN HD", "TVN"]),
    ("TVN 7", "TVN", ["TVN 7 HD", "TVN 7"]),
    ("TVN Fabuła", "TVN", ["TVN Fabuła HD", "TVN Fabuła"]),
    ("TVN24 BiS", "TVN", ["TVN24 BiS HD", "TVN24 BiS"]),
    ("TVN Style", "TVN", ["TVN Style HD", "TVN Style"]),
    ("TVN Turbo", "TVN", ["TVN Turbo HD", "TVN Turbo"]),
]
WSZYSTKIE = [("DE", *k) for k in KANALY] + [("PL", *k) for k in KANALY_PL]
DNI_NAPRZOD = 7
PLIK = "program.json"


def klucz(s):
    s = re.sub(r"\.(de|pl)$", "", s.strip(), flags=re.I).lower().replace("ł", "l")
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


def czytaj(dane, kraj, od, do):
    """-> {klucz kanalu: [[start, koniec, tytul], ...]}"""
    szukane = {klucz(n) for kr, _, _, nn in WSZYSTKIE if kr == kraj for n in nn}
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
    try:
        with open(PLIK, encoding="utf-8") as f:
            stare = {k["n"]: k["p"] for k in json.load(f)["kanaly"]}
    except Exception:
        stare = {}
    zrodla = []
    for kraj, nazwa, url in ZRODLA:
        print("Pobieram:", kraj, nazwa)
        dane = pobierz(url)
        if not dane:
            continue
        try:
            z = czytaj(dane, kraj, od, do)
            print("  kanalow:", len(z))
            zrodla.append((kraj, nazwa, z))
        except Exception as e:
            print("  plik uszkodzony:", e)

    wynik, nowe = [], {"DE": 0, "PL": 0}
    for kraj, nazwa, grupa, nn in WSZYSTKIE:
        naj, naj_p, skad = [], 0, "-"
        for zk, zn, z in zrodla:
            for n in nn if zk == kraj else []:
                lista = z.get(klucz(n), [])
                p = pokrycie(lista, teraz, teraz + 3 * 24 * 60)
                if p > naj_p * 1.15:  # nastepna mozliwosc tylko, gdy wyraznie lepsza
                    naj, naj_p, skad = lista, p, zn
        if naj:
            nowe[kraj] += 1
        else:  # brak nowych danych - zostaje to, co bylo
            naj = [p for p in stare.get(nazwa, []) if p[1] > od]
            skad = "poprzednie dane" if naj else "BRAK"
        print(f"{kraj} {nazwa:18} {len(naj):4} audycji  {skad}")
        wynik.append({"n": nazwa, "g": grupa, "k": kraj, "p": naj})

    for kraj, ile in nowe.items():
        if ile == 0:
            print(f"::warning::{kraj}: zadne zrodlo nie dalo danych")
    if sum(nowe.values()) < 10:
        print("::error::Za malo danych - zostaje stary program.json")
        sys.exit(1)
    with open(PLIK, "w", encoding="utf-8") as f:
        json.dump({"zapis": teraz, "kanaly": wynik}, f, ensure_ascii=False, separators=(",", ":"))
    print("Gotowe:", nowe)


if __name__ == "__main__":
    main()
