# MDViewer on Launchpad

[Launchpad PPA workflow](https://github.com/KhudadadKhawari/MDViewer/actions/workflows/ppa.yml) · [Publisher environment](https://github.com/KhudadadKhawari/MDViewer/settings/environments) · [Ubuntu PPA upload guide](https://ubuntu.com/project/docs/contributors/new-package/upload-packages-to-a-ppa/)

The PPA will be an opt-in Ubuntu software source. The application and Snap are called MDViewer and `mdviewer`. The Debian package and command remain **mdview** so existing installations upgrade in place. Launchpad builds the public binaries from signed source uploads. The separate GitHub release pipeline builds its downloadable packages on GitHub Actions.

## First-time setup for the maintainer

Use a terminal on your own computer. Never put a passphrase, a private key, an encrypted verification message or a confirmation URL in a GitHub issue, chat or commit. The helper creates a dedicated GnuPG home under `~/.local/share/mdviewer-ppa/gnupg`. Back up that directory privately. The primary signing key and the encryption subkey expire after two years.

1. Sign in at [Launchpad](https://launchpad.net/people/+me) with Ubuntu One. Verify a contact email you are comfortable publishing on a public OpenPGP key. Note your Launchpad username, which may differ from your GitHub login. Launchpad's [key guide](https://ubuntu.com/docs/launchpad/user/how-to/import-openpgp-key/) explains the email confirmation.

2. From the MDViewer checkout on the main branch, check that `gpg`, `gh`, `curl` and `python3` are installed. On Ubuntu, use `sudo apt install gnupg gh curl python3` if needed. Use `gh auth login` if the CLI is not already signed in to GitHub with repository administrator access.

   ```sh
   cd ~/MDView
   git pull --ff-only
   ./tools/ppa/setup.sh key
   ```

   Enter the verified email and a strong, unique passphrase. Review the identity before agreeing to send the **public** key to Ubuntu's keyserver. The helper prints the fingerprint. Repeating the key command reuses the dedicated key.

3. On your [Launchpad OpenPGP page](https://launchpad.net/people/+me/+editpgpkeys), import that fingerprint. It can take a while for the public key to be found. To read the confirmation email, run the following command. Paste the entire encrypted block from the email, including its BEGIN and END lines, then press Ctrl+D. Open the decrypted confirmation link privately.

   ```sh
   ./tools/ppa/setup.sh decrypt
   ```

4. On your [Launchpad profile](https://launchpad.net/people/+me), choose **Create a new PPA**, set its URL name to **mdviewer**, select public visibility and activate it. A suitable display name is **MDViewer stable releases**. Complete any additional account prompts Launchpad shows. Verify that your profile lists the confirmed key.

5. Connect the PPA and run the first upload. The helper checks the public archive and the GitHub environment's main-only branch policy. It asks before transferring the encrypted dedicated key and its passphrase to GitHub as separate environment secrets. Both are needed by unattended signing jobs. Only enable this after reviewing the code on main.

   ```sh
   ./tools/ppa/setup.sh connect
   ./tools/ppa/setup.sh publish v1.0.0
   ```

   Enter your Launchpad **username** without a tilde when asked. The connect command enables subsequent automated releases. The publish command submits the existing release to the three target series through GitHub Actions. Run it once. Check the workflow, Launchpad email and the PPA's **View package details** page. A successful file transfer alone does not establish Launchpad acceptance or publication.

## What gets built

| Ubuntu LTS | Series | First PPA version for 1.0.0 |
| --- | --- | --- |
| 22.04 | jammy | 1.0.0-0ppa22.04.1 |
| 24.04 | noble | 1.0.0-0ppa24.04.1 |
| 26.04 | resolute | 1.0.0-0ppa26.04.1 |

The workflow takes the viewer, sample and installation files from the release tag and Debian packaging from the workflow commit. Each series gets its own version with a shared upstream archive. The jobs rebuild the source package inside a clean Ubuntu container, install it, open the fictional sample and check that the file stays unchanged. A disposable key tests source signing. The production job downloads fresh unsigned artifacts, verifies the configured fingerprint, signs and submits only after the checks pass.

## Routine releases and retries

- The **Publish GitHub release** workflow calls the PPA workflow for the new stable tag when the repository variable `PPA_TARGET` is configured. No Snap Store upload occurs.
- For a rehearsal, open **Actions → Launchpad PPA → Run workflow** on main. Enter a published release tag, leave **Sign and submit** unchecked and run. Push and pull request checks do not use publisher secrets.
- If only one series failed, select that series and check **Sign and submit** for a retry. Increase the revision for an already accepted version. Check Launchpad before retrying a partial upload. Do not change an already published upstream archive.
- The GitHub environment `launchpad-ppa` should allow only the main branch. It stores secrets `PPA_PRIVATE_KEY` and `PPA_PASSPHRASE` and the public variable `PPA_FINGERPRINT`. Protect main and limit write access. Anyone who can change trusted workflow code could use these credentials. GitHub environment reviewers can be added if you prefer approval before each upload.
- To pause future automatic uploads, remove the repository variable `PPA_TARGET` using `gh variable delete PPA_TARGET -R KhudadadKhawari/MDViewer`. This does not cancel jobs already running. Remove both environment secrets and revoke the dedicated key if compromised. Renew or rotate the key before expiry, confirm it on Launchpad and repeat the connect step.

## Installation after publication

Replace OWNER with your actual Launchpad username and verify that the package is published for your Ubuntu series. Ubuntu 22.04 may need the Universe component enabled for dependencies.

```sh
sudo add-apt-repository ppa:OWNER/mdviewer
sudo apt update
apt-cache policy mdview
sudo apt install mdview
```

Confirm that the candidate is from the expected PPA. Subsequent published updates are available through normal APT upgrades. The PPA is separate from Ubuntu's default package archive.
