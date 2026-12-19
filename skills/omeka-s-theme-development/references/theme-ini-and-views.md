# theme.ini and view layout notes

Verified against Omeka S v4.2.1 core source (view helper names re-checked in v4.3.0) and the `default` theme v1.9.4 / `freedom` theme in `omeka-s-themes`.

## Validity

`Omeka\Site\Theme\Manager::iniIsValid()` requires only `name` in `[info]`. Everything else is optional; the admin shows `version`, `author`, `author_link`, `description` and checks `omeka_version_constraint`. `theme_link` is a community convention core does not read.

## Override map (copy from the target core version)

| Area | Core template directory (`application/view/omeka/site/`) | Theme override |
|---|---|---|
| Home | `index/` | `view/omeka/site/index/` |
| Items | `item/` (`browse`, `show`, `search`) | `view/omeka/site/item/` |
| Item sets | `item-set/` | `view/omeka/site/item-set/` |
| Media | `media/` | `view/omeka/site/media/` |
| Pages | `page/` | `view/omeka/site/page/` |
| Cross-site search | `cross-site-search/` | `view/omeka/site/cross-site-search/` |
| Layout | n/a | `view/layout/layout.phtml` |
| Shared partials | `application/view/common/` | `view/common/` |

Check `ls application/view/omeka/site` in the targeted core tree; directory names differ between major versions.

## Layout essentials (from the default theme)

```php
<?php
// view/layout/layout.phtml (excerpt)
$this->headLink()->prependStylesheet($this->assetUrl('css/style.css'));
$this->headScript()->prependFile($this->assetUrl('js/default.js'));
?>
<?php echo $this->headLink(); ?> <?php echo $this->headScript(); ?>
<div id="content" role="main"><?php echo $this->content; ?></div>
```

Core assets are addressed with the module argument: `$this->assetUrl('js/global.js', 'Omeka')`.

## Packaging

Release ZIP: one top-level directory named like the theme directory; compiled assets included; no `node_modules`, `.git`, tests. Omeka-S-Cli installs themes from a ZIP URL or `gh:owner/repo#ref` (`omeka-s-cli theme:download ...`).
