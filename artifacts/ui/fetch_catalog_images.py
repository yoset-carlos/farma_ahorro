"""Cache product photos from their official catalog pages for local display."""
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from database import get_connection

DEST = ROOT / "static/images/productos"
DEST.mkdir(exist_ok=True)


def fetch_product(product):
    sku, slug = product
    page_url = "https://inkafarma.pe/producto/" + slug
    try:
        response = requests.get(page_url, timeout=15)
        response.raise_for_status()
        soup = BeautifulSoup(response.text, "html.parser")
        candidates = []
        for tag in soup.select("img, meta[property='og:image']"):
            for attribute in ("src", "data-src", "content"):
                value = tag.get(attribute, "")
                if sku.lower() in value.lower():
                    candidates.append(urljoin(page_url, value))
        if not candidates:
            return {"sku": sku, "source": page_url, "status": "no matching image"}
        image_url = candidates[0]
        if urlparse(image_url).hostname not in {
            "dcuk1cxrnzjkh.cloudfront.net",
            "inkafarmaproductimages.s3.us-west-2.amazonaws.com",
        }:
            return {"sku": sku, "source": page_url, "status": "unrecognized image host"}
        photo = requests.get(image_url, timeout=15)
        photo.raise_for_status()
        image = Image.open(io.BytesIO(photo.content)).convert("RGB")
        image.thumbnail((600, 450), Image.Resampling.LANCZOS)
        image.save(DEST / (sku + ".webp"), "WEBP", quality=88, method=6)
        return {"sku": sku, "source": page_url, "image": image_url, "status": "downloaded"}
    except (requests.RequestException, OSError) as error:
        return {"sku": sku, "source": page_url, "status": type(error).__name__}


if __name__ == "__main__":
    with get_connection() as connection:
        products = [(r["sku"], r["slug"]) for r in connection.execute("SELECT sku, slug FROM medicamentos")]
    with ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(fetch_product, products))
    (DEST / "sources.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(results, ensure_ascii=True))
