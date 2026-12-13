# Landing page

Interactive widgets for the AI Risk Repository's landing page,
[airisk.mit.edu/risks](https://airisk.mit.edu/risks). They're written with
[Preact](https://preactjs.com/) and built into one script and one stylesheet
for the Webflow site.

## Data

The widgets read one JSON file with the papers, their risks and both
taxonomies. To write it from production, run this from the
`pipelines/risk-repository/` folder:

```bash
uv run --env-file=../../.env -m risk_repository.landing_page \
  --output landing-page/public/landing-page.json
```

Git ignores that file.

## Development

```bash
npm install
npm run dev
```

This serves a page at <http://127.0.0.1:5173> with the widgets on it. It loads
the live site's stylesheet, so the widgets look as they will in Webflow. If
you're working on a remote machine, forward the port to see it in your own
browser:

```bash
ssh -L 5173:localhost:5173 <remote host>
```

## Adding a widget to a page

Each widget is an element whose `data-risk-repository` attribute names the
widget and whose `data-src` attribute gives the address of the data file:

```html
<div data-risk-repository="database" data-src="/landing-page.json"></div>
```

`npm run build` writes the script and stylesheet to `dist/`.
