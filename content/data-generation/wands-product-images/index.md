---
showtoc: true
title: "WANDS product images: drawing a picture for every product in the Wayfair WANDS benchmark"
date: 2026-11-30
description: "WANDS, the Wayfair ANnotation DataSet, has no product images. I used my synthetic catalog generator to draw one for each of its 42,994 products, from the product's type and attributes, in 22 seconds. The drawings are a free download under the MIT licence, keyed by WANDS product_id."
slug: wands-product-images
---

## Introduction

[WANDS](https://github.com/wayfair/WANDS), the Wayfair ANnotation DataSet, is one of the few public benchmarks for product search: 42,994 products, 480 queries, and 233,448 judgments of how well a product answers a query. It is a good benchmark, and I use it to keep the relevance numbers of a demo search platform honest.

But WANDS is text only. A product is a title, a description, a class, a category path and a list of attributes, with no picture. Run a demo on it and the results page looks like a spreadsheet, and anyone who goes looking for "WANDS images" or "Wayfair WANDS product images" finds nothing to download.

So I drew them. My synthetic catalog generator already draws a picture for every product it invents, by code, from the product's type and attributes. A small map turns a WANDS product's class, colour, material and features into one of the generator's drawing types and its palette, and the generator draws the rest. The result is **42,994 drawings, one per WANDS product, drawn in 22 seconds**. They are a [public download](#where-to-get-the-wands-images) under the MIT licence, keyed by WANDS `product_id`.

This article builds on two others, and does not repeat them:

- [Generating a synthetic retail and industrial product catalog for search demos](/data-generation/synthetic-retail-and-industrial-catalog/) is about the generator, including [how its drawings are made](/data-generation/synthetic-retail-and-industrial-catalog/#generated-drawings): SVG written by code from a product's own values, with no image model and no photographs.
- My Elasticsearch Labs series on ecommerce search governance, starting with [Why ecommerce search needs governance & how it improves retrieval](https://www.elastic.co/search-labs/blog/ecommerce-search-governance-improve-retrieval) and [Building a control plane to govern ecommerce search](https://www.elastic.co/search-labs/blog/ecommerce-search-governance-control-plane-architecture), is about the search platform whose WANDS persona appears in the screenshots below.

## What they are, and what they are not

**These are synthetic drawings of a product's type and attributes. They are not pictures of the real products.** A WANDS product listed as a grey six-drawer dresser gets a drawing of a grey chest of drawers at roughly the proportions its dimensions give. It does not get a picture of that dresser: no photograph, no listing image and no image model was used, and nothing in a drawing was copied from anywhere.

**Nothing from WANDS went into the generator.** The generator never reads WANDS. The map from WANDS products to drawings lives on the demo's side, in the code that loads WANDS into the search platform. What it hands the generator is a picture manifest: one row per picture, under a random image id that says nothing about the product, holding only words from the generator's own closed drawing vocabulary (a type, a colour, a few counted parts, two proportions). The manifest has no free-text field, so no WANDS title, description or category name can reach the generator. The only thing WANDS and the generator's own catalog share is the drawing code.

**Not every drawing shows the product's own type.** Of the 42,994 drawings, **13,373 (31.1%) show the product's own type**, across the 28 home and furniture types the generator can draw today: rugs, desks, tiles, bar stools, sofas, vanities, wall art, office chairs, chests of drawers and so on. The other **29,621 show only the product's department**, such as furniture, kitchen or lighting, because the generator has no figure for the product's type yet. A department picture is a stand-in for the department, and says so by being the same figure for every product in it, varied only by its frame, line weight and angle. As the generator learns more types, more of WANDS can be drawn as itself.

## How a WANDS product becomes a drawing

### Drawing types the generator already had, or gained

The generator draws a product as its own kind: a sofa as a sofa, a bar stool as a bar stool. Its retail catalog already had a wide vocabulary of shapes, but WANDS is mostly furniture and home goods, so the generator gained the home and furniture types WANDS needed (desks, sideboards, TV stands, kitchen islands, wardrobes, vanities, bar stools and others). It uses those types for its own synthetic products too. Each type is drawn from a few parameters: a colour, counts such as doors, drawers and shelves, a style word such as the base of a chair, and the height and depth as fractions of the width.

| sofa | bar stool | desk | office chair | chest of drawers |
| :---: | :---: | :---: | :---: | :---: |
| ![A grey sofa](images/drawing-sofa.svg) | ![A green counter-height bar stool with a full back and four legs](images/drawing-bar-stool.svg) | ![A tan desk with no drawers](images/drawing-desk.svg) | ![A grey fabric office chair on castors, no arms](images/drawing-office-chair.svg) | ![A white chest of drawers](images/drawing-chest-of-drawers.svg) |

| bookcase | kitchen island | rug | furniture department | kitchen department |
| :---: | :---: | :---: | :---: | :---: |
| ![A dark brown bookcase](images/drawing-bookcase.svg) | ![A natural wood kitchen island with two drawers and wheels](images/drawing-kitchen-island.svg) | ![A tan rug](images/drawing-rug.svg) | ![The furniture department's stand-in, an armchair](images/drawing-fallback-furniture.svg) | ![The kitchen department's stand-in, a saucepan](images/drawing-fallback-kitchen.svg) |

*Drawings from the release. The last two are department stand-ins: every WANDS product in the furniture department whose type the generator does not draw gets the armchair, and every such kitchen product the saucepan.*

The drawings carry no brand, logo or text. In the generator's own catalog a drawing carries the invented brand's mark; for WANDS it gets an unbranded finish instead, whose frame, margin, line weight, dash and grey accent (and, for two types, the angle) are read from the image id, so two products of one type do not all look identical on a results page.

### The map

The map from WANDS to the drawing vocabulary is a single YAML file on the demo's side, chosen from the WANDS catalog alone and never from its queries or judgments, so it cannot tune the pictures to the benchmark. It has four parts:

- **Class to type.** A WANDS product class, or for some types its category when it has no class, picks a drawing type: `Dressers & Chests` is a chest of drawers, `Area Rugs` and `Doormats` are a rug, `Bar Stools` a bar stool, and so on. A class that no type covers falls back to its first-level WANDS category, and each of those maps to exactly one of the generator's 13 departments.
- **Colour and material.** The first of a product's colour, finish or material attributes that holds a known word picks one of the generator's 14 palette colours: `navy blue` is `Navy`, `espresso wood` is `Dark Brown`, `maple` is `Natural`, `stainless steel` is `Silver`. A product that states none is drawn in its type's default colour.
- **Parts.** Where the record states them, its features pick the parts a figure has: the number of drawers on a desk, mesh or fabric on an office chair and whether it has arms or castors, a bar stool's back, seat and base. A part the record does not state is drawn at the type's default.
- **Proportions.** Where a product states its width, height and depth, the drawing uses their ratios, rounded to two decimals, so a tall chest is drawn tall and a low one low.

A run of the map prints its coverage, and the release's numbers above come from that report.

### Essentially no compute

Drawing is the cheap part. The generator wrote all 42,994 SVG files in **22 seconds**, on one machine, with no GPU and no image model. They take 219 MB on disk and **8.9 MB** as the compressed archive in the release. A second run of the same manifest writes byte-identical files, so the set can be rebuilt and checked rather than trusted.

## Before and after, on the WANDS persona

The search platform from my Elasticsearch Labs series serves WANDS as a persona of its own, next to the demo catalogs. Here is its results page for `gray dresser`, one of the WANDS queries the platform is allowed to show (the other half of the queries is held out for the benchmark score and never appears in a demo or a screenshot). The search, the ranking and the twelve products are the same in both; only the pictures differ.

**Before:** without the drawings, every card is a placeholder.

![The WANDS persona's results page for "gray dresser" without the drawings: twelve dresser and chest results, each with an "Image not installed" placeholder](images/wands-before-gray-dresser.png)

**After:** with the drawings installed.

![The same results page for "gray dresser" with the drawings: grey, white, tan and brown chests of drawers, and one armchair](images/wands-after-gray-dresser.png)

The results page now reads as a store. It also shows the limit described above. The eighth result, a five-drawer dresser, is drawn as an armchair: its WANDS record has no product class, the map does not yet name its category for a type, and so it gets the furniture department's stand-in. The other eleven are drawn as chests of drawers, each in the colour the map read from its record.

## Where to get the WANDS images

The drawings are a public release of the generator's repository, [`wands-drawings-42994-20261130`](https://github.com/alexander-marquardt/synthetic-ecommerce-data/releases/tag/wands-drawings-42994-20261130). It has two files, and both download without an account:

- **`images.tar.gz`** (8.9 MB): the 42,994 SVGs, each at `wands/<image id>.svg`. The image id is random and says nothing about the product.
- **`index.csv`**: two columns, `product_id,file`, one row for each WANDS product. It holds no WANDS title, description or other WANDS text, only the id and the file name.

```sh
curl -fLO https://github.com/alexander-marquardt/synthetic-ecommerce-data/releases/download/wands-drawings-42994-20261130/images.tar.gz
curl -fLO https://github.com/alexander-marquardt/synthetic-ecommerce-data/releases/download/wands-drawings-42994-20261130/index.csv
tar -xzf images.tar.gz
```

The release notes give the SHA-256 of each file. To join the drawings to WANDS, read the WANDS `product.csv` (tab separated) and merge on `product_id`:

```python
import pandas as pd

products = pd.read_csv("product.csv", sep="\t")
drawings = pd.read_csv("index.csv")
with_drawing = products.merge(drawings, on="product_id")  # adds `file`, e.g. wands/<image id>.svg
```

Every WANDS product has exactly one row, and every file in the archive is named by exactly one row: the release script refuses to publish a set where that does not hold. A later set of drawings, for example once the generator draws more types, will be a new release under its own tag; a published release's files are never replaced.

**Licence.** The drawings are under the generator's [MIT licence](https://github.com/alexander-marquardt/synthetic-ecommerce-data/blob/main/LICENSE). Use them in a demo, a paper or a product, with the licence notice.

## Credit

WANDS is the Wayfair ANnotation DataSet: Yan Chen, Shujian Liu, Zheng Liu, Weiyi Sun, Linas Baltrunas and Benjamin Schroeder, "WANDS: Dataset for Product Search Relevance Assessment", ECIR 2022, published at <https://github.com/wayfair/WANDS> under the MIT licence.

The drawings are my own work, made with my own generator. This project is not affiliated with, sponsored by or endorsed by Wayfair, and the drawings are not Wayfair's product images.

## Conclusion

A text-only benchmark is fine for a relevance score and poor for a demo. A generator that already draws products from their attributes turns out to be most of what is needed to fix that: one small map from the benchmark's vocabulary to the generator's, a manifest that keeps the two data sets apart, and 22 seconds of drawing. About a third of WANDS is drawn as its own type today, and the rest will follow as the generator learns more types. If you need WANDS images, [download them](#where-to-get-the-wands-images).
