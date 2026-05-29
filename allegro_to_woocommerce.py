import json
import csv
import re

INPUT_FILE = "oferty.json"
OUTPUT_FILE = "woocommerce_import.csv"

WC_COLUMNS = [
    "Type", "SKU", "Name", "Published", "Description",
    "Regular price", "Images", "Categories",
]


def strip_tags(html):
    return re.sub(r"<[^>]+>", "", html).strip()


def get_name(sections):
    for section in sections:
        for item in section["items"]:
            if item["type"] == "TEXT":
                m = re.search(r"<h1[^>]*>(.*?)</h1>", item["content"], re.DOTALL)
                if m:
                    return strip_tags(m.group(1)).strip()
    return ""


def build_description(sections):
    parts = []
    for section in sections:
        items = section["items"]
        texts = [i for i in items if i["type"] == "TEXT"]
        images = [i for i in items if i["type"] == "IMAGE"]

        if texts and images:
            text_html = "".join(t["content"] for t in texts)
            img_tag = f'<img class="aligncenter" src="{images[0]["url"]}" alt="" />'
            parts.append(
                f'<div class="pika-two-cols img-right">\n'
                f'<div class="col-img">{img_tag}</div>\n'
                f'<div class="col-text" style="text-align: center;">\n'
                f"{text_html}\n"
                f"</div>\n"
                f"</div>"
            )
        elif texts:
            parts.append("".join(t["content"] for t in texts))
        elif images:
            for img in images:
                parts.append(f'<img src="{img["url"]}" alt="" />')

    return "\n".join(parts)


def main():
    with open(INPUT_FILE, encoding="utf-8") as f:
        data = json.load(f)

    rows = []
    for offer in data["oferty"]:
        sections = offer["opis"]["sections"]
        name = get_name(sections)
        description = build_description(sections)
        images = ", ".join(offer.get("zdjecia", []))

        rows.append({
            "Type": "simple",
            "SKU": "",
            "Name": name,
            "Published": "1",
            "Description": description,
            "Regular price": "",
            "Images": images,
            "Categories": "",
        })

    with open(OUTPUT_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=WC_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Zapisano {len(rows)} produktow do {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
