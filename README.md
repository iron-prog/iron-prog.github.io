# Deepak Tiwari — Portfolio

A self-hosted, responsive portfolio for software engineering roles, with verified Picard documentation acknowledgement, Hiero Analytics committer experience, upstream contributions, research, and a printable résumé. No Node.js build, hosting subscription, or database needed.

## 1. Local preview on macOS

Extract the ZIP in Downloads. In Terminal:

```bash
cd ~/Downloads/iron-prog-portfolio
python3 -m http.server 8080 --directory site
```

Visit http://localhost:8080/ . Stop the server with Ctrl+C. The initial activity section shows direct GitHub links until the first successful refresh.

## 2. Publish to your own GitHub account

Create a **public** repository called `iron-prog.github.io` on GitHub. If that repository already exists, do not overwrite it; back up its files or create a regular repository called `portfolio` instead (the site URL will then include `/portfolio/`).

Assuming the repository is new and empty:

```bash
cd ~/Downloads/iron-prog-portfolio
git init -b main
git add .
git commit -m "Create personal engineering portfolio"
git remote add origin https://github.com/iron-prog/iron-prog.github.io.git
git push -u origin main
```

If you already have the GitHub CLI, you can create the public repository and push in one command instead of creating it manually and adding the remote. Run `gh auth status` first.

```bash
gh repo create iron-prog.github.io --public --source=. --remote=origin --push
```

Do not run both the manual remote/push commands and the CLI creation command.

On GitHub, open the repository → Settings → Pages → Build and deployment → Source → **GitHub Actions**. Then open Actions → Publish portfolio and refresh activity → Run workflow → main → Run workflow. Once the deployment succeeds, open Settings → Pages → Visit site. For the user repository the expected URL is https://iron-prog.github.io/ .

## 3. Automated updates

The supplied workflow runs on pushes to main, manual requests, and daily (03:17 UTC / 08:47 IST). It fetches only public GitHub information and publishes a static activity snapshot. Counts cover upstream pull requests authored, merged, and reviewed, excluding self-owned repositories; they are search-index snapshots, not a count of individual review submissions. The merged/reviewed lists are sorted by last PR update, and personal projects are sorted by last push. The built-in Actions token is used in the workflow, never embedded in the site. There are no personal-access tokens to create or share.

If automatic refresh is paused or delayed by GitHub (including inactivity policies), the previously deployed static site stays available as long as Pages hosting and the repository remain enabled. You can run the workflow manually at any time. GitHub Pages is not a promise of indefinite hosting; retain the source repository and ZIP backup.

## 4. Update your content

- `site/index.html`: portfolio content, including acknowledgements, metrics, project links, contact.
- `site/style.css`: design and responsive layouts.
- `site/resume.html`: printable résumé.
- `site/script.js`: filtering, copy email, mobile navigation, activity rendering.
- `scripts/refresh_activity.py`: public GitHub snapshot generator.
- `.github/workflows/deploy.yml`: deployment and scheduled refresh.

After editing, run `python3 -m unittest discover -s tests -v`, then `git add . && git commit -m "Update portfolio" && git push`.

To regenerate activity locally, run `python3 scripts/refresh_activity.py` (public GitHub requests, subject to rate limits). A failed refresh preserves the existing JSON. The public GitHub Actions workflow handles this automatically.

## Recognition evidence and scope

- Picard acknowledgement is verified on the official documentation page: https://picard-docs.musicbrainz.org/en/latest/about_picard/acknowledgements.html .
- Hiero Analytics committer role is based on Deepak's supplied professional history. This portfolio does not claim maintainer status or formal employment with the foundation. It links to the project and public PR history; a direct governance or appointment link can be added when available.
- Research/scanning figures are dated snapshots, not dynamically estimated results. The private phone number is omitted. The public email follows the latest profile README.

Official Pages guide: https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site
