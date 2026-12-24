#!/usr/bin/env bash
# What this repository builds at the current flake.lock, as JSON:
#
#   { "outputs": { "<name>": "<store path>" }, "versions": { "<package>": "<version>" } }
#
# flake-update.yml takes one before the update and one after. `outputs` decides
# whether the update matters: a store path is a hash of everything that goes
# into it, so identical paths mean an identical garden. `versions` only
# describes the update, so a package missing from it costs a line in the pull
# request and never hides a change.
#
# Evaluates without building. One system is enough: it is the one CI runs on.
# `shallow=1` because actions/checkout makes a shallow clone, which Nix refuses
# to read otherwise.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

# shellcheck disable=SC2016 # Nix's ${}, not the shell's
nix eval --json --impure --expr '
  let
    flake = builtins.getFlake "git+file://${builtins.getEnv "PWD"}?shallow=1";
    system = "x86_64-linux";
    pkgs = flake.inputs.nixpkgs.legacyPackages.${system};
    paths = prefix: set:
      builtins.listToAttrs (map
        (name: { name = "${prefix}.${name}"; value = set.${name}.outPath; })
        (builtins.attrNames set));
  in
  {
    outputs =
      paths "checks" flake.checks.${system}
      // paths "packages" flake.packages.${system}
      // { formatter = flake.formatter.${system}.outPath; };
    versions = builtins.mapAttrs (_: package: package.version) {
      inherit (pkgs)
        hugo pagefind katex python3 caddy
        black markdownlint-cli2 nixfmt prettier taplo treefmt;
    };
  }'
