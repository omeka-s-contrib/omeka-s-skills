---
name: omeka-s-theme-development
description: Create, customize, and debug Omeka S themes, including config/theme.ini, theme settings, view/layout/layout.phtml, .phtml template overrides, resource page blocks, block templates, assets (CSS, JS, Sass), assetUrl, themeSetting, and packaging. Use when changing how an Omeka S site looks or renders. Not for Omeka Classic themes, WordPress themes, or module PHP logic.
license: MIT (complete terms in LICENSE.txt)
metadata:
  author: omeka-s-contrib
  version: "1.0.1"
---

# Omeka S theme development

Workflow for building or modifying a theme for the public side of Omeka S sites.

## When to use

Anything inside a directory with `config/theme.ini`: layout changes, overriding how items, item sets, media and pages render, adding theme settings, block and page templates, styling and assets.

## 1. Inspect first

1. `config/theme.ini`: `[info]` (`name` required; `version`, `author`, `omeka_version_constraint`) and the `[config]` settings section.
2. `view/layout/layout.phtml` and which templates already exist under `view/`.
3. Build tooling: `package.json`, `gulpfile.js`, `asset/sass/`. Compiled CSS in `asset/css/` is what Omeka serves; if Sass is the source, edit Sass and rebuild, never only the compiled file.
4. Target Omeka S version and `omeka_version_constraint`. Resource page blocks and several settings below are 4.x features; confirm before using them on older installs.
5. Compare with a maintained theme: the bundled `default` theme (<https://github.com/omeka-s-themes/default>) is the smallest reference.

## 2. Anatomy

```text
my-theme/
├── config/theme.ini           [info] + [config] settings + resource page / block template declarations
├── asset/{css,js,img,sass}/
├── view/layout/layout.phtml   outer HTML shell; <?php echo $this->content; ?> prints the page
├── view/common/               partials, block-template/, page-template/, resource-page-block-layout/
├── view/omeka/site/<area>/    overrides of core site templates (index, item, item-set, media, page, ...)
└── theme.jpg                  thumbnail shown in the admin
```

Override a core template by creating the same path under your theme `view/`, mirroring core's `application/view/omeka/site/...` (for example `view/omeka/site/item/show.phtml`). Copy from the target core version, then edit; do not rewrite from memory.

## 3. Theme settings (`[config]` in theme.ini)

Settings are declared as INI keys, one block per element:

```ini
[config]
elements.accent_color.name = "accent_color"
elements.accent_color.type = "Omeka\Form\Element\ColorPicker"
elements.accent_color.options.label = "Main accent color"
elements.accent_color.attributes.value = "#920b0b"
```

Read them in templates with `$this->themeSetting('accent_color')`; asset-type elements (`Omeka\Form\Element\Asset`) are read with `$this->themeSettingAssetUrl('logo')`. Element types seen in the default theme: `Omeka\Form\Element\ColorPicker`, `Omeka\Form\Element\Asset`, `Omeka\Form\Element\HtmlTextarea`, `Number`, `Text`, `Laminas\Form\Element\Select`.

## 4. Resource page blocks, block templates, page templates

The default theme declares, in `theme.ini`:

```ini
resource_page_regions.items.main = "Main"
resource_page_blocks.items.main[] = "values"
block_templates.asset.asset-3-grid = "3 column grid"
```

Regions and blocks name core layouts (`values`, `mediaEmbeds`, ...), which render core partials under `common/resource-page-block-layout/`; a theme may override those partials but need not ship them. Every `block_templates` and `page_templates` entry needs its own theme file: `view/common/block-template/<key>.phtml` and `view/common/page-template/<key>.phtml`. A missing file for a declared template is a bug.

## 5. Templates: helpers worth knowing

All of these are registered view helpers in core 4.2 and 4.3: `assetUrl`, `themeSetting`, `themeSettingAssetUrl`, `siteSetting`, `setting`, `currentSite`, `hyperlink`, `thumbnail`, `pagination`, `params`, `api`, `trigger`, `userIsAllowed`, `userBar`, `pageTitle`, `htmlElement`, `translate` (Laminas), `escapeHtml` (Laminas).

```php
<?php
$this->headLink()->prependStylesheet($this->assetUrl('css/style.css'));
$this->headScript()->prependFile($this->assetUrl('js/default.js'));
?>
<h1><?php echo $this->escapeHtml($item->displayTitle()); ?></h1>
<?php echo $item->displayValues(); ?>
```

- `assetUrl('file')` resolves to the current theme's `asset/` and appends `?v=<theme version>`, so bump `version` in `theme.ini` to bust caches. `assetUrl('file', 'ModuleName')` points to a module's assets.
- Fire `$this->trigger('view.layout')`-style events only where core does; modules rely on the existing ones.

## 6. Decision rules

- Prefer CSS/Sass and `theme.ini` settings over copying large core templates; every copied template must be re-diffed on Omeka S upgrades.
- Keep logic out of templates; use view helpers from modules for anything reusable.
- Keep accessibility: skip link, landmarks, alt text, focus states, colour contrast (the default layout includes a skip link and `role="main"`).
- Translate user-visible strings with `$this->translate('...')`.

## 7. Common mistakes

- Echoing values without `escapeHtml` (see `omeka-s-security`).
- Editing compiled CSS while the Sass source stays unchanged.
- Declaring a block/page template in `theme.ini` without shipping its `.phtml`.
- Hard-coding site URLs or ids instead of `$site`, `$this->url(...)`, or `$this->currentSite()`.
- Forgetting to bump `version` after changing assets (stale browser cache).
- Shipping `node_modules/` or `.git` in the release ZIP.

## 8. Verify

```bash
find . -name '*.phtml' -not -path './node_modules/*' -print0 | xargs -0 -n1 php -l
php -r 'var_dump(parse_ini_file("config/theme.ini", true));'   # parses like Omeka does
npm run build   # only if package.json defines it
```

Then activate the theme on a disposable site (for example with `omeka-s-cli site:add "Test" --slug test --theme my-theme`, or the Playground) and load: home page, a browse page, an item page with media, an item set, a simple page, search, and a narrow viewport. Report what you actually exercised.

## References

- [references/theme-ini-and-views.md](references/theme-ini-and-views.md)
- Official theme docs: <https://omeka.org/s/docs/developer/themes/>; themes: <https://github.com/omeka-s-themes>.
