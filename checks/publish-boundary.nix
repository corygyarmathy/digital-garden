# The publish boundary: what must never leave the vault, what must stop the
# build, and that the same vault always stages the same tree.
#
# Run through the filter AND the renderer, because "not published" is a claim
# about the site: a leak would most plausibly surface in the search index or
# the feed, which nobody looks at. The whole of both trees is searched for each
# private marker rather than the pages where it is expected.
#
# The second layer, the guard that refuses a staged note without its marker,
# lives in dotfiles' module and is tested there.
{
  pkgs,
  # The pipeline as lib/pipeline.nix builds it.
  garden,
}:
let
  inherit (garden) filter renderer;
  ignore = import ../lib/ignore.nix;
  python = pkgs.python3.withPackages (ps: [ ps.pyyaml ]);
in
pkgs.runCommand "check-publish-boundary"
  {
    nativeBuildInputs = [ python ];
    inherit filter;
  }
  ''
    set -euo pipefail
    fail() { echo "FAIL: $*" >&2; exit 1; }
    run() { python3 "$filter/publish-filter.py" "$@" '${ignore.relative}'; }
    # note <path> <frontmatter line> <body>
    note() {
      mkdir -p "$(dirname "$1")"
      printf -- '---\n%s\n---\n\n%b\n' "$2" "$3" > "$1"
    }
    # refused <vault> <exit code> <text the message must contain>
    refused() {
      local rc=0 out
      out=$(run "$1" "$work/refused" "$work/refused.json" 2>&1) || rc=$?
      [ "$rc" -eq "$2" ] || fail "$1: expected exit $2, got $rc: $out"
      grep -qF "$3" <<< "$out" || fail "$1: message does not say '$3': $out"
      [ ! -e "$work/refused" ] || fail "$1: refused, but staged a tree anyway"
    }

    export HOME="$PWD/home"
    mkdir -p "$HOME"
    work=$(mktemp -d)

    # --- what never leaves the vault ----------------------------------------
    vault="$work/vault"
    note "$vault/index.md" 'publish: true' 'Home.'
    note "$vault/Essays/Target.md" 'publish: true' 'Cited by nothing visible.'
    note "$vault/Essays/Open.md" 'publish: true' '<!-- LEAK-html ![[html.png]] [[Target]] -->\n\n# Real Title\n\nVISIBLE-BODY ![[shown.png]] [[Private|a label]]\n\n%% LEAK-percent ![[percent.png]] [[Target]] %%\n\n```\n<!-- KEPT-html --> %% KEPT-percent %%\n```\n\n## Last\n\none two\n\n<!-- LEAK-block\n\n## Hidden\n\nthree four -->'
    note "$vault/Essays/Unclosed.md" 'publish: true' 'BEFORE-unclosed\n\n<!-- LEAK-unclosed ![[unclosed.png]]'
    note "$vault/Private.md" 'publish: false' 'LEAK-false'
    note "$vault/Unmarked.md" 'title: x' 'LEAK-unmarked'
    note "$vault/Broken.md" 'publish: true\ntitle: [' 'LEAK-broken'
    printf 'LEAK-bare\n' > "$vault/Bare.md"
    # Only the literal marker publishes. The others are ignored, not staged for
    # the guard in dotfiles to refuse the whole build over.
    note "$vault/Comment.md" 'publish: true # yes' 'MARKED-comment'
    note "$vault/Key Case.md" 'Publish: true' 'LEAK-key-case'
    note "$vault/Value Case.md" 'publish: TRUE' 'LEAK-value-case'
    note "$vault/Yes.md" 'publish: yes' 'LEAK-yes'
    mkdir -p "$vault/Files"
    for image in shown html percent unclosed unused; do
      echo "$image" > "$vault/Files/$image.png"
    done

    run "$vault" "$work/content" "$work/dates.json"
    ${pkgs.lib.getExe renderer} "$work/content" "$work/site"

    leaks=$(grep -rl LEAK- "$work/content" "$work/site" || true)
    [ -z "$leaks" ] || fail "private text reached: $leaks"
    # Pagefind's fragments are gzipped, so grep cannot see into them.
    find "$work/site/pagefind" -type f -exec sh -c 'gzip -dcq "$1" 2>/dev/null || true' _ {} \; > "$work/index"
    grep -qa VISIBLE-BODY "$work/index" || fail "the search index could not be read"
    ! grep -qa LEAK- "$work/index" || fail "private text reached the search index"

    staged=$(cd "$work/content" && echo *.md)
    [ "$staged" = "comment.md index.md open.md target.md unclosed.md" ] || fail "staged: $staged"
    unmarked=$(grep -L '^publish: true$' "$work/content"/*.md || true)
    [ -z "$unmarked" ] || fail "staged without the exact marker: $unmarked"
    images=$(ls "$work/content/attachments")
    [ "$images" = shown.png ] || fail "attachments published: $images"

    open="$work/content/open.md"
    grep -q '^title: Real Title$' "$open" || fail "a comment hid the leading H1"
    grep -q 'KEPT-html --> %% KEPT-percent %%' "$open" || fail "a comment in code was stripped"
    grep -q '^VISIBLE-BODY .* a label$' "$open" || fail "a private link was not flattened"
    grep -q '^BEFORE-unclosed$' "$work/content/unclosed.md" || fail "text before a comment was lost"
    ! grep -q '^backlinks:' "$work/content/target.md" || fail "a commented link made a backlink"
    ! grep -q 'Hidden' "$open" || fail "a commented heading is in the section map"
    grep -A2 'id: last' "$open" | grep -q 'words: 3$' || fail "commented words were counted"

    # --- the same vault stages the same tree --------------------------------
    # The service skips a rebuild when the staging tree hashes the same.
    cp "$work/dates.json" "$work/dates-before.json"
    run "$vault" "$work/again" "$work/dates.json"
    diff -r "$work/content" "$work/again" || fail "two runs staged different trees"
    cmp "$work/dates-before.json" "$work/dates.json" || fail "an unchanged vault moved the ledger"

    # --- what stops the build -----------------------------------------------
    note "$work/same/A/Some Note.md" 'publish: true' x
    note "$work/same/B/some-note.md" 'publish: true' x
    refused "$work/same" 1 'B/some-note.md'
    note "$work/index-taken/A/Notes.md" 'publish: true' x
    refused "$work/index-taken" 1 'A/Notes.md (/notes/)'
    refused "$work/no-such-vault" 2 'vault not a directory'
    rc=0
    run "$vault" "$vault/inside" "$work/x.json" 2> "$work/err" || rc=$?
    [ "$rc" -eq 2 ] && grep -q 'outside the vault' "$work/err" && [ ! -e "$vault/inside" ] \
      || fail "staging inside the vault was not refused"

    touch "$out"
  ''
