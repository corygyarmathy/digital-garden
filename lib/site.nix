# What this garden is called, where it lives and what it links to: the
# settings that make lib/pipeline.nix produce THIS site rather than a site.
#
# Plain data, exported as the flake's `lib.site` and read in two places. The
# module that runs the garden (dotfiles' `cg.service.digital-garden`) takes its
# option defaults from here, and `nix run .#garden-preview` hands it to the
# pipeline directly, so
# the preview renders the same masthead and footer as the server without
# evaluating a host to find out what they are. That only holds while no host
# overrides these options: change the site here, not in a host's configuration.
#
# The domain is the fleet's, so it is an argument: the fleet routes
# `garden.<domain>`, and is the authority on what <domain> is.
{ domain }:
{
  baseUrl = "garden.${domain}";
  siteTitle = "Cory Gyarmathy";
  siteDescription = "Notes and essays, published from a private vault.";
  # Only destinations that exist. An entry with an empty URL still renders, as
  # muted text, and takes room in the masthead from one that goes somewhere.
  footerLinks = {
    GitHub = "https://github.com/corygyarmathy";
  };
  styleSheet = ./hugo/assets/main.css;
}
