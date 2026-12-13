# Shell guards for a SHARED Docker host.
# Install once on the server:  echo 'source ~/fieldforce/deploy/shell-guards.sh' >> ~/.bashrc
# They intercept commands that can damage OTHER projects on the same host and
# require typing the host's name to proceed. They prevent accidents, not malice:
# anyone in the docker group still has full control of the host.

__guard_confirm() {
  echo "⚠️  '$*' can affect OTHER projects on this shared host."
  read -rp "Type the hostname ($(hostname)) to run it anyway: " __ans
  [[ "$__ans" == "$(hostname)" ]]
}

docker() {
  case "$*" in
    "system prune"*|"volume prune"*|"volume rm"*|"network prune"*|"container prune"*|"image prune -a"*|"rm -f"*|"stop \$(docker ps"*|"kill"*)
      __guard_confirm docker "$@" || { echo "cancelled"; return 1; } ;;
    "compose"*" down"*"-v"*|"compose"*" down"*"--volumes"*)
      [[ "$*" == *"-p fieldforce"* ]] || { __guard_confirm docker "$@" || { echo "cancelled"; return 1; }; } ;;
  esac
  command docker "$@"
}

tailscale() {
  case "$*" in
    "funnel reset"*|"serve reset"*|"down"*|"logout"*)
      __guard_confirm tailscale "$@" || { echo "cancelled"; return 1; } ;;
  esac
  command tailscale "$@"
}

alias ff="$HOME/fieldforce/deploy/ff.sh"
