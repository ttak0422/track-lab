{
  description = "Track Lab skills, checklists, fetch tools and PDF extraction for Track workflows";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";

  outputs =
    { self, nixpkgs }:
    let
      systems = [
        "aarch64-darwin"
        "aarch64-linux"
        "x86_64-linux"
      ];
      forAllSystems =
        f: nixpkgs.lib.genAttrs systems (system: f nixpkgs.legacyPackages.${system});
      checklistPython = pkgs: pkgs.python3.withPackages (ps: [ ps.markdown-it-py ]);
      fetchTool =
        pkgs: name:
        let
          tools = self.packages.${pkgs.stdenv.hostPlatform.system}.fetch-tools;
        in
        pkgs.runCommand name { meta.mainProgram = name; } ''
          install -Dm755 ${tools}/bin/${name} "$out/bin/${name}"
        '';
    in
    {
      packages = forAllSystems (pkgs: rec {
        fetch-tools = pkgs.buildGoModule {
          pname = "track-fetch-tools";
          version = "0.1.0";
          src = ./tools/fetch;
          vendorHash = "sha256-cPoAplgJ8nhdO0rDYmyHuBiZqK1KO4NwUyToasEi6R0=";
        };
        track-fetch-elem = fetchTool pkgs "track-fetch-elem";
        track-fetch-jquants = fetchTool pkgs "track-fetch-jquants";
        track-fetch-kindle = fetchTool pkgs "track-fetch-kindle";
        track-fetch-rss = fetchTool pkgs "track-fetch-rss";
        track-fetch-web = fetchTool pkgs "track-fetch-web";

        track-checklist = pkgs.writeShellApplication {
          name = "track-checklist";
          runtimeInputs = [ (checklistPython pkgs) ];
          text = ''
            exec python3 ${./tools/checklist/track_checklist.py} "$@"
          '';
        };

        track-lab-skills = pkgs.runCommand "track-lab-skills" { } ''
          dest="$out/share/agent-skills"
          mkdir -p "$dest"
          for skill in ${./plugins/note/skills}/* ${./plugins/task/skills}/*; do
            test -f "$skill/SKILL.md"
            test ! -e "$dest/$(basename "$skill")"
            cp -R "$skill" "$dest/"
          done
        '';

        pdf-engine = pkgs.rustPlatform.buildRustPackage {
          pname = "track-pdf-engine";
          version = "0.1.0";
          src = pkgs.lib.cleanSourceWith {
            src = ./tools/pdf-engine;
            filter = path: _type: baseNameOf path != "target";
          };
          cargoLock.lockFile = ./tools/pdf-engine/Cargo.lock;
          buildInputs = pkgs.lib.optionals pkgs.stdenv.hostPlatform.isDarwin [ pkgs.libiconv ];
          # The PDF contract is exercised against this binary by checks.pdf-extraction.
          doCheck = false;
        };

        extract-pdf = pkgs.writeShellApplication {
          name = "track-extract-pdf";
          runtimeInputs = [ pdf-engine pkgs.python3 ];
          text = ''
            exec python3 ${./plugins/note/skills/track-clip/scripts/extract_pdf.py} "$@"
          '';
        };

        check-pdf-intake = pkgs.writeShellApplication {
          name = "track-lab-check-pdf-intake";
          runtimeInputs = [ pdf-engine pkgs.python3 ];
          text = ''
            if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
              printf '%s\n' 'usage: track-lab-check-pdf-intake /absolute/path/to/compatible/track [lab-source-root]' >&2
              exit 2
            fi
            if [ "$#" -eq 1 ]; then
              exec python3 ${./scripts/check-pdf-intake.py} "$1" ${self}
            fi
            exec python3 ${./scripts/check-pdf-intake.py} "$@"
          '';
        };

        intake-check = pkgs.writeShellApplication {
          name = "track-lab-intake-check";
          runtimeInputs = [ pdf-engine pkgs.python3 ];
          text = ''
            track_binary=""
            manifest=""
            while [ "$#" -gt 0 ]; do
              case "$1" in
                --track)
                  [ "$#" -ge 2 ] || { printf '%s\n' '--track requires a path' >&2; exit 2; }
                  track_binary="$2"
                  shift 2
                  ;;
                --manifest)
                  [ "$#" -ge 2 ] || { printf '%s\n' '--manifest requires a path' >&2; exit 2; }
                  manifest="$2"
                  shift 2
                  ;;
                --help|-h)
                  printf '%s\n' 'usage: track-lab-intake-check --track /path/to/compatible/track [--manifest snapshot.json]'
                  exit 0
                  ;;
                *)
                  printf 'unknown argument: %s\n' "$1" >&2
                  exit 2
                  ;;
              esac
            done
            if [ -z "$track_binary" ]; then
              printf '%s\n' 'an explicit --track binary is required' >&2
              exit 2
            fi
            case "$track_binary" in
              /*) ;;
              *) track_binary="$PWD/$track_binary" ;;
            esac

            python3 ${./scripts/check-pdf-intake.py} "$track_binary" ${self}
            web_args=(--track "$track_binary")
            if [ -n "$manifest" ]; then
              web_args+=(--manifest "$manifest")
            fi
            python3 ${./scripts/check-web-intake.py} "''${web_args[@]}"
          '';
        };

        # Fetch each tarball using its lockfile integrity hash, including Dependabot updates.
        textlint = pkgs.buildNpmPackage {
          pname = "track-lab-textlint";
          version = "0.1.0";
          src = ./nix/textlint;
          # Check the original version constraints before importNpmLock substitutes store URLs.
          preConfigure = ''
            npm ci --dry-run --offline --ignore-scripts --no-audit --no-fund
          '';
          npmDeps = pkgs.importNpmLock { npmRoot = ./nix/textlint; };
          npmConfigHook = pkgs.importNpmLock.npmConfigHook;
          dontNpmBuild = true;
          nativeBuildInputs = [ pkgs.makeWrapper ];
          installPhase = ''
            runHook preInstall
            mkdir -p $out/lib
            cp -r node_modules $out/lib/node_modules
            makeWrapper ${pkgs.nodejs}/bin/node $out/bin/textlint \
              --add-flags $out/lib/node_modules/textlint/bin/textlint.js \
              --set NODE_PATH $out/lib/node_modules
            runHook postInstall
          '';
        };

        update-textlint-deps = pkgs.writeShellApplication {
          name = "track-lab-update-textlint-deps";
          runtimeInputs = [ pkgs.python3 ];
          text = ''
            exec python3 ${./scripts/update-textlint-deps.py} "$@"
          '';
        };

        lint = pkgs.writeShellApplication {
          name = "track-lab-lint";
          runtimeInputs = [
            textlint
            pkgs.git
          ];
          text = ''
            if [ "$#" -gt 0 ]; then
              exec textlint "$@"
            fi
            # The file list is relative, so resolve it against the repo root
            # rather than wherever the caller happens to stand.
            cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)"
            mapfile -d "" files < <(find plugins README.md -name '*.md' -print0)
            if [ "''${#files[@]}" -eq 0 ]; then
              # textlint exits 0 on an empty argument list, which would read as
              # a clean run.
              echo "track-lab-lint: no Markdown files found under $PWD" >&2
              exit 1
            fi
            exec textlint "''${files[@]}"
          '';
        };

        # Track owns the vault CLI. Lab only contributes its own commands and skills.
        track-lab = pkgs.buildEnv {
          name = "track-lab";
          paths = [ track-lab-skills track-checklist fetch-tools extract-pdf ];
          pathsToLink = [ "/bin" "/share/agent-skills" ];
        };
        default = track-lab;
      });

      apps = forAllSystems (pkgs: rec {
        extract-pdf = {
          type = "app";
          program = "${self.packages.${pkgs.stdenv.hostPlatform.system}.extract-pdf}/bin/track-extract-pdf";
        };
        check-pdf-intake = {
          type = "app";
          program = "${self.packages.${pkgs.stdenv.hostPlatform.system}.check-pdf-intake}/bin/track-lab-check-pdf-intake";
        };
        intake-check = {
          type = "app";
          program = "${self.packages.${pkgs.stdenv.hostPlatform.system}.intake-check}/bin/track-lab-intake-check";
        };
        update-textlint-deps = {
          type = "app";
          program = "${self.packages.${pkgs.stdenv.hostPlatform.system}.update-textlint-deps}/bin/track-lab-update-textlint-deps";
        };
        lint = {
          type = "app";
          program = "${self.packages.${pkgs.stdenv.hostPlatform.system}.lint}/bin/track-lab-lint";
        };
        # Keep the existing developer entry point for nix run.
        default = lint;
      });

      # Core CLI integration needs an explicitly supplied compatible track binary;
      # Nix runs the lab-side manifest tests and PDF extraction contract offline.
      checks = forAllSystems (pkgs: {
        track-lab =
          let
            packages = self.packages.${pkgs.stdenv.hostPlatform.system};
          in
          assert packages.default == packages.track-lab;
          pkgs.runCommand "track-lab-check" { nativeBuildInputs = [ (checklistPython pkgs) ]; } ''
            lab=${packages.default}
            diff -r ${packages.track-lab-skills}/share/agent-skills "$lab/share/agent-skills"
            test ! -e "$lab/bin/track"
            for name in elem jquants kindle rss web; do
              test -x "$lab/bin/track-fetch-$name"
            done

            python3 ${./tools/checklist/test_checklist.py} "$lab/bin/track-checklist"
            python3 ${./tools/checklist}/test_stage.py

            "$lab/bin/track-fetch-web" --note ${./tools/fetch/internal/web/testdata/minimal.html} > note.md
            grep -Fq 'One short paragraph' note.md

            python3 - <<'PY'
            import runpy
            from pathlib import Path
            pdf = runpy.run_path("${./plugins/note/skills/track-clip/tests/test_extract_pdf.py}")["pdf"]
            Path("input.pdf").write_bytes(pdf(["Track Lab"]))
            PY
            "$lab/bin/track-extract-pdf" input.pdf --text-out text.txt --original-out original.pdf
            cmp input.pdf original.pdf
            printf 'Track Lab\f' | cmp - text.txt
            touch "$out"
          '';
        fetch-tools = self.packages.${pkgs.stdenv.hostPlatform.system}.fetch-tools;
        skills = pkgs.runCommand "track-lab-skills-check" { nativeBuildInputs = [ pkgs.python3 ]; } ''
          python3 ${self}/scripts/test-openskills-layout.py
          dest=${self.packages.${pkgs.stdenv.hostPlatform.system}.track-lab-skills}/share/agent-skills
          for skill in ${./plugins/note/skills}/* ${./plugins/task/skills}/*; do
            diff -r "$skill" "$dest/$(basename "$skill")"
          done
          touch "$out"
        '';

        pdf-extraction = pkgs.runCommand "track-pdf-extraction-check" {
          nativeBuildInputs = [ pkgs.python3 self.packages.${pkgs.stdenv.hostPlatform.system}.pdf-engine ];
        } ''
          python3 ${./plugins/note/skills/track-clip/tests/test_extract_pdf.py} \
            ${./plugins/note/skills/track-clip/scripts/extract_pdf.py}
          touch "$out"
        '';
        web-manifest = pkgs.runCommand "track-web-manifest-check" {
          nativeBuildInputs = [ pkgs.python3 ];
        } ''
          python3 ${./scripts/check-web-intake.py} --self-test
          touch "$out"
        '';
        lint = pkgs.runCommand "track-lab-lint-check" { } ''
          export HOME="$TMPDIR"
          cd ${self}
          ${self.packages.${pkgs.stdenv.hostPlatform.system}.lint}/bin/track-lab-lint
          touch "$out"
        '';
      });

      devShells = forAllSystems (pkgs: {
        default = pkgs.mkShell {
          packages = [
            self.packages.${pkgs.stdenv.hostPlatform.system}.textlint
            self.packages.${pkgs.stdenv.hostPlatform.system}.track-checklist
            self.packages.${pkgs.stdenv.hostPlatform.system}.extract-pdf
            self.packages.${pkgs.stdenv.hostPlatform.system}.pdf-engine
            pkgs.python3
            pkgs.go
            pkgs.cargo
            pkgs.rustc
          ];
          buildInputs = pkgs.lib.optionals pkgs.stdenv.hostPlatform.isDarwin [ pkgs.libiconv ];
        };
      });
    };
}
