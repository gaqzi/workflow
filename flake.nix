{
  description = "skills-private development shell";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
  inputs.bjornstack.url = "github:gaqzi/bjornstack";

  outputs = { self, nixpkgs, bjornstack }:
    let
      systems = [ "x86_64-linux" "aarch64-darwin" ];
      forEachSystem = nixpkgs.lib.genAttrs systems;
    in
    {
      devShells = forEachSystem (system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
          # Update on purpose: the newest stable minor nixpkgs has.
          python = pkgs.python315;
        in
        {
          # Every tool the scripts and tests call, named even when stdenv
          # already provides it. Not here, installed system-wide: git, bd,
          # dolt, claude, rex and ccli (see README, Development setup).
          default = pkgs.mkShell {
            packages = [
              python
              pkgs.uv
              pkgs.jq
              pkgs.vim
              pkgs.neovim
              pkgs.bash
              pkgs.coreutils
              pkgs.gnused
              pkgs.gawk
              pkgs.gnugrep
              pkgs.findutils
              pkgs.diffutils
              bjornstack.packages.${system}.default
            ];
            # script/bootstrap re-runs itself through nix develop until it sees
            # this; without it, bootstrap never stops.
            FLAKE_DEV_SHELL = "skills-private";
            UV_PYTHON = "${python}/bin/python3";
            UV_PYTHON_DOWNLOADS = "never";
          };
        });
    };
}
