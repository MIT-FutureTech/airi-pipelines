# Risk repository landing page

Interactive widgets for the
[AI Risk Repository's landing page](https://airisk.mit.edu/risks)

## Data

The widgets read one JSON file with the papers, risks and taxonomies. To
generate it, run this from the `pipelines/risk-repository/` folder:

```bash
uv run --env-file=../../.env -m risk_repository.landing_page \
  --output landing-page/public/landing-page.json
```

## Development

```bash
npm install
npm run dev
```

This serves a page at <http://127.0.0.1:5173> with the widgets on it.

### Adding a widget to a page

Each widget is an element whose `data-risk-repository` attribute names the
widget and whose `data-src` attribute gives the address of the data file:

```html
<div data-risk-repository="database" data-src="/landing-page.json"></div>
```

### Building

`npm run build` writes the script and stylesheet to `dist/`. From there, they
can be uploaded to Webflow.
