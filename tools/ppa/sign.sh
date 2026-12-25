#!/usr/bin/env bash
# Sign in a fresh keyring. Dry runs use a disposable identity and never call dput.
set -euo pipefail
set +x
mode=$1
root=$(realpath "$2")
export GNUPGHOME
GNUPGHOME=$(mktemp -d)
trap 'gpgconf --kill gpg-agent || true; rm -rf "$GNUPGHOME"' EXIT
umask 077
case "$mode" in
  test)
    export PPA_PASSPHRASE
    PPA_PASSPHRASE=$(openssl rand -hex 20)
    gpg --batch --pinentry-mode loopback --passphrase-fd 0 \
      --quick-generate-key 'MDViewer test only <test@example.invalid>' rsa2048 sign 1d <<<"$PPA_PASSPHRASE"
    PPA_FINGERPRINT=$(gpg --batch --with-colons --list-secret-keys | awk -F: '$1=="fpr" && !seen++ {print $10}')
    ;;
  upload)
    [[ $GITHUB_REPOSITORY == KhudadadKhawari/MDViewer && $GITHUB_REF == refs/heads/main ]]
    [[ $PPA_TARGET =~ ^[a-z0-9][a-z0-9+.-]*/[a-z0-9][a-z0-9+.-]*$ ]]
    [[ $PPA_FINGERPRINT =~ ^[A-F0-9]{40}$ && -n $PPA_PASSPHRASE && -n $PPA_PRIVATE_KEY ]]
    printf '%s\n' "$PPA_PRIVATE_KEY" | gpg --batch --import
    unset PPA_PRIVATE_KEY
    ;;
  *) exit 2 ;;
esac
actual=$(gpg --batch --with-colons --list-secret-keys | awk -F: '$1=="sec"{primary=1} $1=="fpr"&&primary {print $10; primary=0}')
[[ $actual == "$PPA_FINGERPRINT" ]]
cat > "$GNUPGHOME/sign" <<'SIGN'
#!/bin/bash
exec gpg --batch --no-tty --pinentry-mode loopback --passphrase-fd 3 "$@" 3<<<"$PPA_PASSPHRASE"
SIGN
chmod 700 "$GNUPGHOME/sign"
shopt -s nullglob
changes=("$root"/ppa-*/mdview_*_source.changes)
(( ${#changes[@]} >= 1 && ${#changes[@]} <= 3 ))
for file in "${changes[@]}"; do
  grep -Fxq 'Architecture: source' "$file"
  grep -Fxq 'Source: mdview' "$file"
  grep -Eq '^Distribution: (jammy|noble|resolute)$' "$file"
  debsign -p"$GNUPGHOME/sign" -k"$PPA_FINGERPRINT" "$file"
  stem=${file%_source.changes}
  for signed in "$stem.dsc" "${stem}_source.buildinfo" "$file"; do
    gpg --batch --verify "$signed"
  done
  (cd "$(dirname "$file")" && awk '/^Checksums-Sha256:/{on=1;next} /^[^ ]/{on=0} on{print $1 "  " $3}' "$file" | sha256sum -c -)
done
unset PPA_PASSPHRASE
if [[ $mode == upload ]]; then
  for file in "${changes[@]}"; do
    dput "ppa:$PPA_TARGET" "$file"
    echo "Submitted $(basename "$file") to ppa:$PPA_TARGET. Check Launchpad for acceptance and build results."
  done
fi
