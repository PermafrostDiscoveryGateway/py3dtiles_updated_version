{
  description = "A demo of sqlite-web and multiple postgres services";
  inputs = {
    nixpkgs.url = "github:autra/nixpkgs/postgresql_pgpointcloud";
    flake-parts.url = "github:hercules-ci/flake-parts";
    systems.url = "github:nix-systems/default";
    process-compose-flake.url = "github:Platonic-Systems/process-compose-flake";
    services-flake.url = "github:juspay/services-flake";
  };
  outputs = inputs:
    inputs.flake-parts.lib.mkFlake { inherit inputs; } {
      systems = import inputs.systems;
      imports = [
        inputs.process-compose-flake.flakeModule
      ];
      perSystem =
        let
          dbName = "tethys";
          testDbName = "tethys_test";
          port = 15436;
          socketDir = "/tmp";
        in
        { self', pkgs, config, lib, ... }: {
          # `process-compose.foo` will add a flake package output called "foo".
          # Therefore, this will add a default package that you can build using
          # `nix build` and run using `nix run`.
          process-compose."default" = { config, ... }:
            {
              imports = [
                inputs.services-flake.processComposeModules.default
                ./nix/pg_tileserv_service.nix
              ];

              services.postgres."pg1" = {
                package = pkgs.postgresql;
                enable = true;
                extensions = (ps: with ps; [
                  postgis
                  pointcloud
                ]);
                port = port;
                socketDir = socketDir;
                initialDatabases = [
                  {
                    name = dbName;
                    schemas = [ sql/init_tethys.sql ];
                  }
                  {
                    name = testDbName;
                  }
                ];
              };
              # rely on PG* env var
              services.pg_tileserv = {
                enable = true;
              };
            };

          devShells.default = pkgs.mkShell {
            name = "shom_tiler";
            # I wish I could do this, but currently not supported
            # see possibly https://github.com/juspay/services-flake/issues/366
            # inputsFrom = [
            #   config.process-compose."default".services.outputs.devShell
            # ];
            buildInputs = with pkgs; [ python310 pg_tileserv postgresql ];
            env = rec {
              PGPORT = toString port;
              PGDATABASE = dbName;
              PGHOST = socketDir;
              PYTEST_INPUT_CONN = "postgresql:///${testDbName}?host=${PGHOST}&port=${PGPORT}";
              PYTEST_INPUT_SCHEMA = "test_input";
              PYTEST_OUTPUT_CONN = PYTEST_INPUT_CONN;
              PYTEST_OUTPUT_SCHEMA = "test_output";
              PYTEST_OUTPUT_TABLE = "sonde_output";
            };
            shellHook = ''
              set -h #remove "bash: hash: hashing disabled" warning !
              # https://nixos.org/manual/nixpkgs/stable/#python-setup.py-bdist_wheel-cannot-create-.whl
              SOURCE_DATE_EPOCH=$(date +%s)
              # Let's allow compiling stuff
              export LD_LIBRARY_PATH="${pkgs.lib.makeLibraryPath (with pkgs; [ zlib stdenv.cc.cc ])}":LD_LIBRARY_PATH;

              export VENVPATH=.venv

              if ! [ -d $VENVPATH ]; then
                python -m venv $VENVPATH
              fi

              source $VENVPATH/bin/activate

              export TMPDIR=/tmp/pipcache

              if [ ! -x $VENVPATH/bin/tethys_tiler ] > /dev/null 2>&1; then
                python -m pip install --cache-dir=$TMPDIR --upgrade pip
                python -m pip install --cache-dir="$TMPDIR" -e .\[postgres,las,ply,dev,doc,pack\]
                # keep this line after so that ipython deps doesn't conflict with other deps
                python -m pip install ipython debugpy
              fi
            '';
          };
        };
    };
}
