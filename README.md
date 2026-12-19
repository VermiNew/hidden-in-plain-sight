<!--
description: hidden-in-plain-sight - zabawne enkodery, które chowają tekst w filmach i dźwięku; opis metod, podglądy, instalacja i użycie krok po kroku.
-->

# hidden-in-plain-sight

Zabawne enkodery, które chowają wiadomość w filmie albo dźwięku. Człowiek da radę ją odczytać, jeśli wie, jak patrzeć. Screenshot, stopklatka czy OCR zwykle nic nie dadzą.

Każda metoda ma też dekoder (`reveal`), który odczyta wiadomość z pliku, nawet po kompresji MP4 (YouTube, Messenger, Discord).

| Metoda | Co widzi odbiorca | Jak odczytać |
|---|---|---|
| [`motion`](#motion---tekst-widoczny-tylko-w-ruchu) | szum, w którym w ruchu widać litery | po prostu oglądać, nie zatrzymywać |
| [`spectrogram`](#spectrogram---tekst-w-dźwięku) | szum w dźwięku | spektrogram (Audacity) |
| [`slitscan`](#slitscan---tekst-w-jednej-tajnej-kolumnie) | migający szum | ułożyć jedną kolumnę z każdej klatki obok siebie |
| [`xorframes`](#xorframes---dwie-klatki-które-razem-dają-tekst) | szum | nałożyć dwie konkretne klatki (XOR / „Różnica”) |
| [`subliminal`](#subliminal---jedna-klatka-z-tekstem) | szum z ledwo widocznym mignięciem | oglądać klatka po klatce |

---

## Instalacja (Windows, PowerShell 7)

1. Zainstaluj Pythona 3.10 lub nowszego (np. `winget install Python.Python.3.12`).
2. Sklonuj repo i wejdź do folderu:
   ```powershell
   git clone https://github.com/VermiNew/hidden-in-plain-sight.git
   cd hidden-in-plain-sight
   ```
3. Zainstaluj zależności (ffmpeg przychodzi razem z `imageio-ffmpeg`, nie trzeba go instalować osobno):
   ```powershell
   pip install -r requirements.txt
   ```
4. Sprawdź, czy działa:
   ```powershell
   python hips.py list
   ```

## Użycie

```powershell
python hips.py encode <metoda> "WIADOMOŚĆ|DRUGI EKRAN" -o plik.mp4
python hips.py reveal <metoda> plik.mp4
```

- `|` dzieli wiadomość na kolejne ekrany.
- `python hips.py encode <metoda> --help` pokazuje wszystkie opcje danej metody.
- `--seed 123` daje za każdym razem ten sam film, co przydaje się przy testach.

---

## `motion` - tekst widoczny tylko w ruchu

<img src="docs/previews/motion.gif" width="384" alt="motion - animacja"> <img src="docs/previews/motion_reveal.png" width="384" alt="motion - odkryte">

Dwie warstwy losowego szumu jadą w przeciwne strony: kropki w literach w górę, reszta w dół. **Każda pojedyncza klatka to czysty szum**, więc na screenshocie nic nie ma. W trakcie odtwarzania mózg grupuje kropki, które poruszają się razem, i widać litery. Po lewej to, co widzi odbiorca, po prawej wynik dekodera.

```powershell
python hips.py encode motion "SIEMA|TO JEST|UKRYTE" -o dla_kolegi.mp4
python hips.py reveal motion dla_kolegi.mp4
```

Przydatne opcje: `--screen-seconds 4` (dłużej na ekran), `--cell 6` (grubsze kropki, odporniejsze na kompresję), `--refresh 0.08` (trudniej odczytać narzędziami).

## `spectrogram` - tekst w dźwięku

<img src="docs/previews/spectrogram.png" width="640" alt="spectrogram - odkryte">

Napis jest „narysowany” w częstotliwościach. Ucho słyszy jednostajny szum, a spektrogram pokazuje słowa. Dźwięk można zapisać jako WAV albo od razu wstawić jako ścieżkę audio filmu, np. filmu z metody `motion`. Wychodzi wtedy zagadka z dwiema warstwami.

```powershell
python hips.py encode spectrogram "TAJNE HASŁO" -o haslo.wav
python hips.py encode spectrogram "TAJNE HASŁO" --into dla_kolegi.mp4 -o dla_kolegi_2.mp4
python hips.py reveal spectrogram dla_kolegi_2.mp4
```

Ręcznie: Audacity → otwórz plik → kliknij nazwę ścieżki → **Spektrogram**.

## `slitscan` - tekst w jednej tajnej kolumnie

<img src="docs/previews/slitscan.gif" width="384" alt="slitscan - animacja">

<img src="docs/previews/slitscan_reveal.png" width="640" alt="slitscan - odkryte">

Cały kadr to migający szum, poza jedną tajną kolumną. W każdej klatce ta kolumna pokazuje kolejny „plasterek” napisu. Gdy wytnie się ją z każdej klatki i ułoży obok siebie, czas staje się osią X i wychodzi tekst. Enkoder wypisuje numer kolumny jako klucz. Dekoder bez klucza sprawdza wszystkie kolumny i sam znajduje właściwą.

```powershell
python hips.py encode slitscan "ZAJRZYJ W SZCZELINĘ" -o szczelina.mp4
python hips.py reveal slitscan szczelina.mp4
```

## `xorframes` - dwie klatki, które razem dają tekst

<img src="docs/previews/xorframes.png" width="784" alt="xorframes - klatka A, klatka B, A XOR B">

Cały film to szum telewizyjny. Dwie klatki daleko od siebie są powiązane: B = A XOR litery. Każda z osobna to idealny szum (jak szyfr z kluczem jednorazowym), a dopiero razem pokazują tekst (po prawej). Enkoder wypisuje numery klatek jako klucz. Dekoder bez klucza sprawdza wszystkie pary.

```powershell
python hips.py encode xorframes "XOR|DZIAŁA" -o xor.mp4
python hips.py reveal xorframes xor.mp4
python hips.py reveal xorframes xor.mp4 --pair 30 135     # z kluczem
```

Ręcznie: zrób zdjęcia obu klatek (VLC: klawisz **E** przesuwa o klatkę, **Shift+S** robi zdjęcie), wrzuć je jako warstwy do GIMP-a i ustaw tryb mieszania **Różnica**.

## `subliminal` - jedna klatka z tekstem

<img src="docs/previews/subliminal.gif" width="384" alt="subliminal - animacja"> <img src="docs/previews/subliminal_reveal.png" width="384" alt="subliminal - odkryte">

Kilka sekund szumu, a w nim jedna klatka (na każdy ekran wiadomości), w której litery są „nadrukowane” w szum. Przy normalnej prędkości widać tylko lekkie mignięcie. Wiadomość widać dopiero klatka po klatce (VLC: klawisz **E**).

```powershell
python hips.py encode subliminal "MIGNĘŁO?" -o mig.mp4
python hips.py reveal subliminal mig.mp4
```

---

## Pomysł na zagadkę wielopoziomową

1. `subliminal`: w mignięciu napis „POSŁUCHAJ”.
2. `spectrogram` w dźwięku tego samego filmu: numery klatek, np. „30 135”.
3. `xorframes`: te dwie klatki dają właściwą wiadomość.

## Ograniczenia

- Platformy, które mocno zmniejszają rozdzielczość (np. podgląd na telefonie), mogą zgubić drobne kropki. Wtedy pomaga większe `--cell`.
- Kompresja audio obcina wysokie tony, dlatego `spectrogram` domyślnie mieści się w paśmie 1,5–9 kHz.
- To zabawa, nie szyfrowanie: kto zna metodę, ten odczyta wiadomość.

## Struktura

```
hips.py                 punkt wejścia (list / encode / reveal)
encoders/common.py      czcionki, maski tekstu, zapis i odczyt wideo/audio
encoders/<metoda>.py    każda metoda: kodowanie + odczyt
tools/make_previews.py  generuje obrazki w docs/previews/
```

Podglądy odświeżysz poleceniem `python tools/make_previews.py`.

---

Proudly cooperated with Claude.
