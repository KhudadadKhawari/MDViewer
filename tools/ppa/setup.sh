#!/usr/bin/env bash
# Run interactively on the maintainer's computer. Never use the personal keyring.
set +x
set -euo pipefail
umask 077
repo=KhudadadKhawari/MDViewer
environment=launchpad-ppa
export GNUPGHOME="$HOME/.local/share/mdviewer-ppa/gnupg"
mkdir -p "$GNUPGHOME"
chmod 700 "$GNUPGHOME"
if [[ -t 0 ]]; then export GPG_TTY="$(tty)"; fi

fingerprint() {
  gpg --batch --with-colons --list-secret-keys |
    awk -F: '$1=="sec"{main=1} $1=="fpr" && main {print $10;main=0}'
}

prompt_password() {
  read -rs -p 'Dedicated PPA key passphrase: ' password
  echo
  [[ -n $password ]] || { echo "Passphrase required." >&2; exit 1; }
}

# Supply the passphrase via a file descriptor, never on the command line.
key_command() {
  gpg --batch --pinentry-mode loopback --passphrase-fd 3 "$@" 3<<<"$password"
}

case "${1:-}" in
  key)
    fpr=$(fingerprint)
    if [[ -z $fpr ]]; then
      echo 'The public key will contain the email you enter. Use a verified Launchpad email you are willing to publish.'
      read -r -p 'Launchpad email: ' email
      [[ $email =~ ^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]+$ ]] || exit 1
      prompt_password
      read -rs -p 'Repeat passphrase: ' again
      echo
      [[ $password == "$again" ]] || { echo 'Passphrases differ.' >&2; exit 1; }
      unset again
      key_command --quick-generate-key "MDViewer PPA <$email>" rsa3072 sign 2y
      fpr=$(fingerprint)
    fi
    [[ $fpr =~ ^[A-F0-9]{40}$ ]]
    if ! gpg --with-colons --list-keys "$fpr" | awk -F: '$1=="sub" && $12~/e/{ok=1} END{exit !ok}'; then
      if [[ -z ${password:-} ]]; then prompt_password; fi
      key_command --quick-add-key "$fpr" rsa3072 encr 2y
    fi
    unset password
    gpg --fingerprint "$fpr"
    echo 'Publishing your public key exposes its email address and fingerprint publicly.'
    read -r -p 'Send this public key to keyserver.ubuntu.com? [y/N] ' answer
    [[ $answer == [yY] ]] || exit 0
    gpg --keyserver hkps://keyserver.ubuntu.com --send-keys "$fpr"
    echo "Paste this fingerprint at https://launchpad.net/people/+me/+editpgpkeys"
    echo "$fpr"
    echo "After the email arrives, run ./tools/ppa/setup.sh decrypt"
    ;;
  decrypt)
    echo 'Paste the complete encrypted Launchpad message, including the BEGIN and END lines, then press Ctrl+D.' >&2
    gpg --decrypt
    ;;
  connect)
    fpr=$(fingerprint)
    [[ $fpr =~ ^[A-F0-9]{40}$ ]] || { echo 'Run the key step first.' >&2; exit 1; }
    gh auth status --hostname github.com >/dev/null
    read -r -p 'Your Launchpad username (without ~): ' owner
    [[ $owner =~ ^[a-z0-9][a-z0-9+.-]*$ ]] || exit 1
    target="$owner/mdviewer"
    curl -fsS --max-time 20 "https://api.launchpad.net/1.0/~$owner/+archive/ubuntu/mdviewer" |
      python3 -c 'import sys,json; a=json.load(sys.stdin); sys.exit(0 if a.get("publish") is True and a.get("private") is False and a.get("repository_format") == "Debian" else "Expected a public, enabled mdviewer PPA.")'
    policy=$(gh api "repos/$repo/environments/$environment/deployment-branch-policies" \
      --jq '.branch_policies | map(.type + ":" + .name) | join(",")')
    [[ $policy == branch:main ]] || { echo 'Expected the launchpad-ppa environment to allow only main.' >&2; exit 1; }
    echo "Check that Launchpad has confirmed $fpr on your account."
    echo "This will store the dedicated signing key and its passphrase as GitHub environment secrets in $repo."
    echo "New releases from main will automatically submit source packages to ppa:$target."
    read -r -p 'Enable publishing? [y/N] ' answer
    [[ $answer == [yY] ]] || exit 0
    prompt_password
    # Avoid testing against a cached passphrase. This agent belongs to our isolated home.
    gpgconf --kill gpg-agent
    key=$(key_command --armor --export-secret-keys "$fpr")
    [[ $key == *'BEGIN PGP PRIVATE KEY BLOCK'* ]]
    printf '%s\n' "$key" | gh secret set PPA_PRIVATE_KEY -R "$repo" --env "$environment"
    unset key
    printf '%s' "$password" | gh secret set PPA_PASSPHRASE -R "$repo" --env "$environment"
    unset password
    gh variable set PPA_FINGERPRINT -R "$repo" --env "$environment" --body "$fpr"
    # Set the activation switch last, only after configuring both environment secrets.
    gh variable set PPA_TARGET -R "$repo" --body "$target"
    echo "Connected ppa:$target. Run ./tools/ppa/setup.sh publish v1.0.0 for the first upload."
    ;;
  publish)
    tag=${2:-v1.0.0}
    [[ $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] || exit 1
    gh workflow run ppa.yml -R "$repo" --ref main -f release_tag="$tag" -f publish=true -f series=all -f revision=1
    echo "Monitor https://github.com/$repo/actions/workflows/ppa.yml and then check Launchpad."
    ;;
  *)
    echo 'Usage: ./tools/ppa/setup.sh key | decrypt | connect | publish v1.0.0' >&2
    exit 2
    ;;
esac
