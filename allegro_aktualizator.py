"""
=============================================================
  ALLEGRO AKTUALIZATOR OFERT
  Masowa aktualizacja opisów i zdjęć w istniejących ofertach
=============================================================

Instrukcja użycia:
1. Uzupełnij dane w pliku 'config.json' (Client ID, Client Secret)
2. Przygotuj plik 'oferty.json' z listą ofert do aktualizacji
3. Uruchom: python allegro_aktualizator.py
"""

import json
import os
import sys
import time
import base64
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

try:
    import requests
except ImportError:
    print("\n[!] Brak biblioteki 'requests'. Zainstaluj ją komendą:")
    print("    pip install requests")
    sys.exit(1)


# ===================== KONFIGURACJA =====================

CONFIG_FILE = "config.json"
OFFERS_FILE = "oferty.json"
TOKEN_FILE = "token.json"

USER_AGENT = "Aktualizator ofert/1.0.0 +https://github.com/zelka43/allegro-aktualizator"

DEFAULT_CONFIG = {
    "client_id": "WPISZ_SWOJ_CLIENT_ID",
    "client_secret": "WPISZ_SWOJ_CLIENT_SECRET",
    "redirect_uri": "http://localhost:8000",
    "api_url": "https://api.allegro.pl",
    "auth_url": "https://allegro.pl"
}

EXAMPLE_OFFERS = {
    "_komentarz": "Poniżej przykład - zmień dane na swoje oferty",
    "opis_wzorcowy": {
        "sections": [
            {
                "items": [
                    {
                        "type": "TEXT",
                        "content": "<p>Tu wklej swój opis HTML wzorcowy, który ma być wspólny dla wszystkich ofert.</p>"
                    }
                ]
            }
        ]
    },
    "oferty": [
        {
            "offer_id": "1234567890",
            "opis": None,
            "zdjecia": [
                "https://adres-twojego-zdjecia-1.jpg",
                "https://adres-twojego-zdjecia-2.jpg"
            ]
        },
        {
            "offer_id": "9876543210",
            "opis": None,
            "zdjecia": [
                "https://adres-innego-zdjecia-1.jpg",
                "https://adres-innego-zdjecia-2.jpg"
            ]
        }
    ]
}


# ===================== AUTORYZACJA =====================

class AuthHandler(BaseHTTPRequestHandler):
    """Przechwytuje kod autoryzacyjny z przekierowania OAuth."""
    auth_code = None

    def do_GET(self, *args, **kwargs):
        query = parse_qs(urlparse(self.path).query)
        if "code" in query:
            AuthHandler.auth_code = query["code"][0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(
                "<html><body><h2>Autoryzacja udana!</h2>"
                "<p>Możesz zamknąć tę kartę i wrócić do terminala.</p>"
                "</body></html>".encode("utf-8")
            )
        else:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b"Brak kodu autoryzacyjnego.")

    def log_message(self, format, *args):
        pass  # Wyłącz logi serwera


def load_config():
    """Wczytuje konfigurację lub tworzy plik z domyślnymi wartościami."""
    if not os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2, ensure_ascii=False)
        print(f"\n[!] Utworzono plik '{CONFIG_FILE}' — uzupełnij go swoimi danymi.")
        print("    Instrukcja jak zdobyć Client ID i Client Secret jest w pliku INSTRUKCJA.docx")
        sys.exit(0)

    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        config = json.load(f)

    if config["client_id"] == "WPISZ_SWOJ_CLIENT_ID":
        print(f"\n[!] Uzupełnij plik '{CONFIG_FILE}' swoimi danymi z Allegro Developer Portal.")
        sys.exit(0)

    return config


def get_auth_header(config):
    """Tworzy nagłówek Basic Auth z Client ID i Client Secret."""
    credentials = f"{config['client_id']}:{config['client_secret']}"
    encoded = base64.b64encode(credentials.encode()).decode()
    return f"Basic {encoded}"


def authorize(config):
    """Przeprowadza autoryzację OAuth2 (Authorization Code flow)."""
    print("\n--- AUTORYZACJA ---")

    # Sprawdź czy mamy zapisany token
    if os.path.exists(TOKEN_FILE):
        with open(TOKEN_FILE, "r") as f:
            token_data = json.load(f)

        # Spróbuj odświeżyć token
        refreshed = refresh_token(config, token_data.get("refresh_token"))
        if refreshed:
            return refreshed["access_token"]
        else:
            print("[i] Token wygasł, potrzebna ponowna autoryzacja...")

    # Nowa autoryzacja
    auth_url = (
        f"{config['auth_url']}/auth/oauth/authorize"
        f"?response_type=code"
        f"&client_id={config['client_id']}"
        f"&redirect_uri={config['redirect_uri']}"
    )

    print(f"\n[1] Otwieram przeglądarkę — zaloguj się na Allegro i zatwierdź dostęp.")
    print(f"    Jeśli przeglądarka się nie otworzyła, wejdź ręcznie pod:")
    print(f"    {auth_url}\n")

    webbrowser.open(auth_url)

    # Uruchom lokalny serwer i czekaj na przekierowanie
    server = HTTPServer(("localhost", 8000), AuthHandler)
    server.timeout = 120
    print("[2] Czekam na potwierdzenie z Allegro (maks. 2 minuty)...")
    server.handle_request()

    if not AuthHandler.auth_code:
        print("\n[!] Nie otrzymano kodu autoryzacyjnego. Spróbuj ponownie.")
        sys.exit(1)

    # Wymień kod na token
    print("[3] Wymieniam kod na token dostępowy...")
    response = requests.post(
        f"{config['auth_url']}/auth/oauth/token",
        headers={
            "Authorization": get_auth_header(config),
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": USER_AGENT
        },
        data={
            "grant_type": "authorization_code",
            "code": AuthHandler.auth_code,
            "redirect_uri": config["redirect_uri"]
        }
    )

    if response.status_code != 200:
        print(f"\n[!] Błąd autoryzacji: {response.status_code}")
        print(response.text)
        sys.exit(1)

    token_data = response.json()
    with open(TOKEN_FILE, "w") as f:
        json.dump(token_data, f, indent=2)

    print("[OK] Autoryzacja zakończona pomyślnie!\n")
    return token_data["access_token"]


def refresh_token(config, refresh_token_value):
    """Odświeża token dostępowy."""
    if not refresh_token_value:
        return None

    response = requests.post(
        f"{config['auth_url']}/auth/oauth/token",
        headers={
            "Authorization": get_auth_header(config),
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": USER_AGENT
        },
        data={
            "grant_type": "refresh_token",
            "refresh_token": refresh_token_value,
            "redirect_uri": config["redirect_uri"]
        }
    )

    if response.status_code == 200:
        token_data = response.json()
        with open(TOKEN_FILE, "w") as f:
            json.dump(token_data, f, indent=2)
        print("[OK] Token odświeżony.\n")
        return token_data
    return None


# ===================== OPERACJE NA OFERTACH =====================

def get_api_headers(access_token):
    """Zwraca nagłówki do wywołań API."""
    return {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.allegro.public.v1+json",
        "Content-Type": "application/vnd.allegro.public.v1+json",
        "User-Agent": USER_AGENT
    }


def get_offer(config, access_token, offer_id):
    """Pobiera aktualne dane oferty."""
    url = f"{config['api_url']}/sale/product-offers/{offer_id}"
    response = requests.get(url, headers=get_api_headers(access_token))

    if response.status_code == 200:
        return response.json()
    else:
        print(f"  [!] Błąd pobierania oferty {offer_id}: {response.status_code}")
        print(f"      {response.text[:200]}")
        return None


def clean_description(description):
    """
    Czyści opis z tagów/atrybutów nieobsługiwanych przez Allegro.
    """
    import re
    if description is None:
        return None

    def clean_text(text):
        # Usuń inline style i class
        text = re.sub(r'\s*style="[^"]*"', '', text, flags=re.IGNORECASE)
        text = re.sub(r'\s*class="[^"]*"', '', text, flags=re.IGNORECASE)
        # Usuń <span>, <font> (zachowaj zawartość)
        text = re.sub(r'<span[^>]*>(.*?)</span>', r'\1', text, flags=re.IGNORECASE|re.DOTALL)
        text = re.sub(r'<font[^>]*>(.*?)</font>', r'\1', text, flags=re.IGNORECASE|re.DOTALL)
        # <div> → <p>
        text = re.sub(r'<div[^>]*>', '<p>', text, flags=re.IGNORECASE)
        text = re.sub(r'</div>', '</p>', text, flags=re.IGNORECASE)
        # <strong> → <b> (Allegro akceptuje tylko <b>)
        text = re.sub(r'<strong[^>]*>', '<b>', text, flags=re.IGNORECASE)
        text = re.sub(r'</strong>', '</b>', text, flags=re.IGNORECASE)
        # Usuń <b>/<i>/<em> z nagłówków (Allegro nie pozwala na subtagi w h1/h2)
        def strip_inline_from_headings(m):
            tag = m.group(1)
            inner = re.sub(r'</?(?:b|i|em|strong)>', '', m.group(2), flags=re.IGNORECASE)
            return f'<{tag}>{inner}</{tag}>'
        text = re.sub(r'<(h[12])>(.*?)</\1>', strip_inline_from_headings, text, flags=re.IGNORECASE|re.DOTALL)
        # Usuń <br>
        text = re.sub(r'<br\s*/?>', '', text, flags=re.IGNORECASE)
        # Usuń komentarze HTML (np. <!--StartFragment-->)
        text = re.sub(r'<!--.*?-->', '', text, flags=re.DOTALL)
        # Usuń puste nagłówki (np. <h2></h2>)
        text = re.sub(r'<(h[12])>\s*</\1>', '', text, flags=re.IGNORECASE)
        # Owij samodzielne <b>...</b> w <p> (Allegro wymaga blokowych: h1, h2, p, ul, ol)
        # Znajduje <b> które nie są wewnątrz <p> lub <li>
        def wrap_bare_b(text):
            return re.sub(r'(?<=>)\s*(<b>.*?</b>)\s*(?=<[^/]|$)', r'<p>\1</p>', text, flags=re.IGNORECASE|re.DOTALL)
        text = wrap_bare_b(text)
        # Wyciągnij <ol>/<ul> z <p> (Allegro nie akceptuje ol/ul wewnątrz p)
        text = re.sub(r'<p>\s*(<(?:ol|ul)[\s>])', r'\1', text, flags=re.IGNORECASE)
        text = re.sub(r'(</(?:ol|ul)>)\s*</p>', r'\1', text, flags=re.IGNORECASE)
        # Usuń puste <p></p>
        text = re.sub(r'<p>\s*</p>', '', text, flags=re.IGNORECASE)
        return text

    if isinstance(description, dict) and "sections" in description:
        for section in description.get("sections", []):
            for item in section.get("items", []):
                if item.get("type") == "TEXT" and "content" in item:
                    item["content"] = clean_text(item["content"])
    return description


def update_offer(config, access_token, offer_id, description=None, images=None):
    """
    Aktualizuje ofertę (opis i/lub zdjęcia) za pomocą PATCH.
    Ważne: Dla tablic (images, description) Allegro stosuje zasadę
    'wszystko albo nic' — trzeba podać kompletną listę.
    """
    url = f"{config['api_url']}/sale/product-offers/{offer_id}"
    payload = {}

    if description is not None:
        payload["description"] = clean_description(description)

    if images is not None:
        payload["images"] = images

    if not payload:
        print(f"  [!] Brak zmian dla oferty {offer_id} — pomijam.")
        return None

    response = requests.patch(
        url,
        headers=get_api_headers(access_token),
        json=payload
    )

    if response.status_code in [200, 202]:
        return response.json()
    else:
        print(f"  [!] Błąd aktualizacji oferty {offer_id}: {response.status_code}")
        print(f"      {response.text[:300]}")
        return None


# ===================== WSTAWIANIE ZDJĘĆ DO OPISU =====================

# Kolejność zdjęć w sekcjach opisu (numery zdjęć 1-12, liczone od 1).
# Sekcja 1 i 13 (pierwsza i ostatnia) nie mają zdjęć — tylko tekst.
# Sekcje 2-12 mają po jednym IMAGE — tu wstawiamy zdjęcia w tej kolejności:
OPIS_IMAGE_ORDER = [2, 4, 6, 8, 3, 10, 9, 5, 11, 7, 12]


def build_description_with_images(template_description, image_urls):
    """
    Bierze wzorcowy opis i listę 12 URL-i zdjęć.
    Wstawia zdjęcia do sekcji opisu w kolejności OPIS_IMAGE_ORDER.

    Zdjęcia główne oferty: image_urls[0] - image_urls[11] (kolejność 1-12)
    Zdjęcia w opisie: wg OPIS_IMAGE_ORDER — np. sekcja 2 dostaje zdjęcie nr 2,
                       sekcja 3 dostaje zdjęcie nr 4, itd.
    """
    import copy
    desc = copy.deepcopy(template_description)
    sections = desc.get("sections", [])

    # Znajdź sekcje zawierające IMAGE i podmień URL-e
    image_section_index = 0
    for section in sections:
        items = section.get("items", [])
        for item in items:
            if item.get("type") == "IMAGE":
                if image_section_index < len(OPIS_IMAGE_ORDER):
                    # OPIS_IMAGE_ORDER zawiera numery 1-12, indeksy w liście to 0-11
                    img_number = OPIS_IMAGE_ORDER[image_section_index]
                    img_index = img_number - 1  # nr 2 → indeks 1

                    if img_index < len(image_urls):
                        item["url"] = image_urls[img_index]
                    else:
                        print(f"    [!] Brak zdjęcia nr {img_number} — za mało zdjęć w liście.")

                    image_section_index += 1

    return desc


# ===================== GŁÓWNA LOGIKA =====================

def load_offers():
    """Wczytuje listę ofert do aktualizacji."""
    if not os.path.exists(OFFERS_FILE):
        with open(OFFERS_FILE, "w", encoding="utf-8") as f:
            json.dump(EXAMPLE_OFFERS, f, indent=2, ensure_ascii=False)
        print(f"\n[!] Utworzono przykładowy plik '{OFFERS_FILE}'.")
        print(f"    Uzupełnij go swoimi ofertami i uruchom skrypt ponownie.")
        sys.exit(0)

    with open(OFFERS_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def main():
    print("=" * 55)
    print("  ALLEGRO AKTUALIZATOR OFERT")
    print("  Masowa zmiana opisów i zdjęć")
    print("=" * 55)

    # 1. Wczytaj konfigurację
    config = load_config()

    # 2. Wczytaj oferty
    offers_data = load_offers()
    offers = offers_data.get("oferty", [])
    default_description = offers_data.get("opis_wzorcowy")

    if not offers:
        print("\n[!] Brak ofert w pliku. Uzupełnij sekcję 'oferty'.")
        sys.exit(0)

    print(f"\n[i] Znaleziono {len(offers)} ofert do aktualizacji.")
    print(f"[i] Kolejność zdjęć w opisie: {OPIS_IMAGE_ORDER}")
    print(f"[i] Zdjęcia główne oferty: 1-12 po kolei\n")

    # 3. Autoryzacja
    access_token = authorize(config)

    # 4. Aktualizuj oferty
    print("--- AKTUALIZACJA OFERT ---\n")

    success_count = 0
    error_count = 0

    for i, offer in enumerate(offers, 1):
        offer_id = offer.get("offer_id")
        if not offer_id:
            print(f"  [{i}/{len(offers)}] Brak offer_id — pomijam.")
            error_count += 1
            continue

        print(f"  [{i}/{len(offers)}] Aktualizuję ofertę {offer_id}...", end=" ")

        image_urls = offer.get("zdjecia", [])

        # Opis: jeśli oferta ma gotowy opis (z generatora), użyj go.
        # Jeśli nie (null), zbuduj z szablonu wzorcowego.
        if offer.get("opis"):
            description = offer["opis"]
        elif default_description and image_urls:
            description = build_description_with_images(default_description, image_urls)
        elif default_description:
            description = default_description
        else:
            description = None

        # Zdjęcia główne oferty = lista URL-i w kolejności 1-12
        images = image_urls if image_urls else None

        result = update_offer(config, access_token, offer_id, description, images)

        if result:
            print("OK")
            success_count += 1
        else:
            error_count += 1

        # Pauza między requestami (żeby nie przekroczyć limitów)
        if i < len(offers):
            time.sleep(0.5)

    # 5. Podsumowanie
    print(f"\n--- PODSUMOWANIE ---")
    print(f"  Zaktualizowano: {success_count}")
    print(f"  Błędy:          {error_count}")
    print(f"  Łącznie:        {len(offers)}")
    print()


if __name__ == "__main__":
    main()
