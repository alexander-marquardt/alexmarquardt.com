# For local testing the following commands are useful
  rm -rf public/
  hugo server -D --baseURL http://localhost:1313/ --appendPort=false

# No dollar amounts and no token totals in articles
#
# What a piece of work cost is stated as a share or a ratio, never in dollars
# and never as a token total (issue #41). The size of one request or one run in
# tokens is fine, as long as the article never says exactly how many requests
# or runs there were (the maintainer, 2026-12-19); review checks that part. Before pushing, and in both workflows before
# `hugo` builds:
#
#   python3 scripts/check_dollar_amounts.py
#
# It names the file and line of each `$` before a digit, and of each "USD" or
# "dollars" next to a number, and of each token count tied to a period or
# stated as a total ("40M tokens a week", "a total of 2M tokens"), under content/. The few amounts that are not a
# cost (a shopper's quoted query, catalogue prices, the share-options article)
# are listed in scripts/dollar_amounts_allowed.txt with the reason for each;
# a new article gets no entry. Its tests:
#
#   python3 -m unittest discover -s scripts -p 'test_*.py'

# E-commerce demo assets
#
# The pages under /ecommerce-demo-assets/ are DERIVED, not written. The
# listings are read out of static/ecommerce-demo-assets/images/ at build time
# by content/ecommerce-demo-assets/_content.gotmpl and
# layouts/partials/asset-gallery.html:
#
#   a directory of images        -> one listing page
#   a directory of directories   -> an index, plus one listing page each
#
# ...except that when every child of a directory is itself a directory of
# PICTURES, the page shows one thumbnail per child -- the image named by
# demoAssets.cover -- linking to that child's page, rather than a list of
# links. These images exist to be looked at, and an index of a hundred product
# lines makes browsing five hundred drawings five hundred clicks. The index
# stays the answer where a child is a directory of DIRECTORIES, which has no
# single picture that stands for it.
#
# The tree is read to the BOTTOM, not to a fixed depth, so a section filed
# several levels deep -- the industrial drawings are one per product LINE,
# under <product type>/<product id>/ -- gets a page at every level.
#
# THE PAGE PATH MIRRORS THE FILE PATH. A directory's page is published at the
# URL its own images are served from:
#
#   /ecommerce-demo-assets/images/industrial/end_mill_square/OST-K663-0001/card.png
#   /ecommerce-demo-assets/images/industrial/end_mill_square/OST-K663-0001/   <- its page
#   /ecommerce-demo-assets/images/industrial/end_mill_square/                 <- its category
#   /ecommerce-demo-assets/images/industrial/                                 <- its section
#   /ecommerce-demo-assets/images/                                            <- the index
#
# so stripping segments off an image URL always lands on a page. Before this
# the two hierarchies merely shared names -- the files were under images/ and
# the pages were not -- and /ecommerce-demo-assets/images/industrial/ was a
# 404 while /ecommerce-demo-assets/industrial/ was a 200. The PAGES moved; no
# image URL changed, which is why it was done this way round. The old page
# URLs are kept alive as Hugo aliases (a redirect to the new one).
#
# The content adapter passes an explicit `url` for each page. Hugo lowercases
# a path it derives itself, and a product id is uppercase, so without it the
# page for OST-K663-0001/ is published at ost-k663-0001/ -- a second directory
# beside the images on Linux, and INVISIBLE on macOS, where the two collapse
# into one. scripts/verify_rendered_listings.py compares the paths
# case-sensitively for exactly that reason.
#
# So adding images, a category, or a whole section needs no edit to any
# content file. data/asset_sections.yaml optionally adds a sentence of
# provenance to a section; it never lists a file.
#
# The industrial drawings are a FROZEN SAMPLE: 181 product lines (about 15
# per product type), from an earlier version of the generator that drew one PNG
# per product line. They are not republished. The current generator draws one
# SVG per SKU and ships them as a release bundle that a demo serves itself, so
# no demo should point at this site's drawings. The importer that copied them
# here, its URL check and its tests were removed with the trim (issues #14 and
# #15).
#
# A BUILD THAT SUCCEEDS IS NOT EVIDENCE THE PAGES LIST ANYTHING. Build on the
# version .hugo-version pins -- not on whatever brew installed; both workflows
# read that file -- and count what came out:
#
#   hugo --minify
#   python3 scripts/verify_rendered_listings.py
#
# It checks four things on the BUILT output: every image directory has a page
# at the path that mirrors it, matched case-sensitively; every page lists what
# its directory holds; every page URL that existed before the mirror still
# resolves; and the published image files are exactly the ones on disk, so a
# page change cannot move an image. Both workflows run it -- the tests one on
# every pull request, the deploy one before the artifact is uploaded.

# Measured figures in the self-improvement article (data/self_improvement_measures.json)
#
# The "who does the work" figures of the article on an agent orchestrator that
# improves itself (issue #47) are fields of data/self_improvement_measures.json:
# the issues opened per month in the fleet's repositories by the origin their
# Source: line names (the maintainer, the fleet's own channels, or no line),
# the orchestration code's merged PRs per month against the whole fleet's, and
# the maintainer's rulings by the month first ruled.
# scripts/self_improvement_measures.py writes it from the GitHub API and the
# rulings file; its docstring defines each field. The file holds aggregate
# counts only: no issue title, number or body text, and no repository is
# named. Re-record it with the command in its "command" field. Its counting is
# pinned on fixed data by tests/test_self_improvement_measures.py:
#
#   python3 -m unittest discover -s tests

# Measured figures in the articles (data/slop_measures.json)
#
# The "AI slop" article (issue #32) is written from data/slop_measures.json,
# not the other way round: every figure it quotes is a field of that file.
# scripts/slop_measures.py writes it from the main repository's first-parent
# history, the agent fleet's recorded red spells and job log, and the list of
# checks required on main; its docstring defines each field. The file holds
# aggregate counts only: no commit subject, issue title or repository name.
# Re-record it with the command in its "command" field; the file also keeps the
# main commit and the time it was measured at. Its counting is pinned on fixed
# data by tests/test_slop_measures.py:
#
#   python3 -m unittest discover -s tests
