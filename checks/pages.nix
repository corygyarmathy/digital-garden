# What the published pages say and how they are laid out, asserted over a small
# vault rendered by the real pipeline. The assertions are in pages/test.py.
#
# They live here, not in dotfiles' VM check, so that a change to a template or
# the stylesheet fails in this repository, where it can be fixed in the same
# pull request, and not in the nightly update that carries every flake input.
#
# The vault is separate from lib/hugo/fixture on purpose. That one is edited to
# look at; the assertions here depend on how these notes are written.
{
  pkgs,
  mkGarden,
  site,
}:
let
  # The real site's name, because the masthead's steps are measured around it.
  # The rest is made up so that a hard-coded value shows, and one link has no
  # URL.
  garden = mkGarden (
    {
      inherit pkgs;
    }
    // site
    // {
      baseUrl = "garden.test.invalid";
      siteDescription = "A test garden.";
      footerLinks = {
        GitHub = "https://github.com/example/test";
        Resume = "";
      };
    }
  );
in
pkgs.runCommand "check-pages"
  {
    nativeBuildInputs = [
      (pkgs.python3.withPackages (ps: [ ps.pyyaml ]))
      pkgs.chromium
    ];
    # The widest face the masthead's steps were measured in; see main.css.
    FONTCONFIG_FILE = pkgs.makeFontsConf { fontDirectories = [ pkgs.dejavu_fonts ]; };
    FILTER = garden.filter;
    RENDERER = pkgs.lib.getExe garden.renderer;
    IGNORE = (import ../lib/ignore.nix).relative;
    SITE_TITLE = site.siteTitle;
    SITE_LINKS = builtins.toJSON site.footerLinks;
    VAULT = ./pages/vault;
  }
  ''
    export HOME="$PWD/home"
    mkdir -p "$HOME"
    python3 ${./pages/test.py}
    touch "$out"
  ''
