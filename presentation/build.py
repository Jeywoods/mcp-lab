import json
from pathlib import Path

from pptx import Presentation
from pptx.util import Pt

BASE_DIR = Path(__file__).resolve().parent


def build(slides_path=None, output_path=None):
    slides_path = Path(slides_path or BASE_DIR / "slides.json")
    output_path = Path(output_path or BASE_DIR / "output" / "presentation.pptx")

    data = json.loads(slides_path.read_text(encoding="utf-8"))
    deck = Presentation()

    title_slide = deck.slides.add_slide(deck.slide_layouts[0])
    title_slide.shapes.title.text = data["title"]
    title_slide.placeholders[1].text = data.get("subtitle", "")

    for slide_data in data["slides"]:
        slide = deck.slides.add_slide(deck.slide_layouts[1])
        slide.shapes.title.text = slide_data["title"]

        bullets = slide_data.get("bullets") or []
        if not bullets:
            continue

        body = slide.placeholders[1].text_frame
        body.text = bullets[0]
        for bullet in bullets[1:]:
            body.add_paragraph().text = bullet
        for paragraph in body.paragraphs:
            paragraph.font.size = Pt(24)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    deck.save(output_path)
    return output_path


if __name__ == "__main__":
    print(build())
