#!/bin/bash

# 사용법: ./convert_to_md.sh "URL" [출력파일명]

URL="${1:-https://developers.openai.com/codex/cli/reference}"
OUTPUT_FILE="${2:-page.md}"

echo "Fetching $URL..."

HTML="$(curl -Ls "$URL")"
TITLE="$(printf '%s' "$HTML" | sed -n 's/.*<title[^>]*>\(.*\)<\/title>.*/\1/ip' | head -n1 | sed -E 's/[[:space:]]+/ /g; s/^ +| +$//g')"
DOMAIN="$(echo "$URL" | sed -E 's#(https?://[^/]+).*#\1#')"

{
  [ -n "$TITLE" ] && printf '# %s\n\n' "$TITLE"

  printf '%s' "$HTML" \
  | html2markdown --domain="$DOMAIN" \
    --plugin-table \
    --opt-table-cell-padding-behavior="minimal" \
    --opt-table-header-promotion \
    --include-selector="main,article,body" \
    --exclude-selector="nav,header,footer,aside,script,style,noscript,form,button,input,select,textarea,svg,canvas,dialog,iframe,video,audio, 
a[href^=\"#\"],a[href*=\"skip\"], 
.toc,[class*=toc],[id*=toc],[class*=sidebar],[id*=sidebar],[class*=nav],[id*=nav],[class*=breadcrumb],[class*=search],[class*=menu],[class*=cookie],[class*=modal],[class*=popup],[class*=overlay],[class*=banner],[class*=ads],[class*=\"md:hidden\"]" \
  | sed -E \
      -e '/^[[:space:]]*(Skip to|Back to top|Jump to|Table of contents)[[:space:]]*$/Id' \
      -e 's/([^!])\[([^\]\[]+)\]\([^)]+\)/\1\2/g' \
      -e 's/^\[([^\]\[]+)\]\([^)]+\)/\1/g' \
      -e 's/<(https?:\/\/[^>]+)>//g' \
  | sed -E ':a; /^\s*$/ { N; s/^\s*\n\s*$//; ta; }' \
  | sed -E 's/[[:space:]]+$//'
} > "$OUTPUT_FILE"

echo "Done! Saved to $OUTPUT_FILE"
