{ config, lib, pkgs, ... }:
{
  options = {
    services.pg_tileserv = {
      enable = lib.mkEnableOption "Enable pg_tileserv service";
      package = lib.mkPackageOption pkgs "pg_tileserv" { };
    };
  };
  config =
    let
      cfg = config.services.pg_tileserv;
    in
    lib.mkIf cfg.enable {
      settings.processes.pg_tileserv = {
        command = "${lib.getExe cfg.package}";
      };
    };
}
