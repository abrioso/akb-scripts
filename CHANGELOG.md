# Changelog

All notable changes to this repository are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and releases use [Calendar Versioning](https://calver.org/) with the scheme
`vYYYY.MM.MICRO`: the year and month of the release, plus a counter that starts
at `0` and increases for each further release in the same month.

## [v2026.12.1] - 2026-12-18

### Changed

- images2pdf: pillow-heif upgraded from 1.5.0 to 1.9.0 (#9).

### Fixed

- Dependabot: pip directories are listed explicitly, so each update is opened
  as a single pull request instead of two duplicates (#10).

## [v2026.12.0] - 2026-12-18

First tagged release. It covers the scripts already on `main` and the
following changes.

### Fixed

- images2pdf: transparent areas of PNG images (RGBA, LA, P with transparency)
  are now filled with white instead of the colour stored behind them (#3).
- images2pdf: 16-bit greyscale PNGs are rescaled to 8 bits instead of
  rendering as black pages; CMYK and other image modes are converted to RGB (#3).
- images2pdf: pages follow natural, case-insensitive file name order, so
  `IMG_2` comes before `IMG_10` (#3).
- images2pdf: hidden files such as macOS `._*` files are ignored (#3).
- images2pdf: the script exits with status 1 when no PDF could be created, and
  writes warnings and errors to stderr (#3).

### Changed

- images2pdf: comments, messages and `--help` text are now in English; the
  positional argument is named `folder` (#3).
- images2pdf: Pillow upgraded from 12.3.0 to 13.0.0; Python 3.11 or later is
  now required (#5).

### Added

- images2pdf: README with setup, usage, output location, exit codes and
  limitations, linked from the root README (#3).
- Dependabot version updates for the pip requirements under `python/`,
  targeting `develop` (#4).

[v2026.12.1]: https://github.com/abrioso/akb-scripts/compare/v2026.12.0...v2026.12.1
[v2026.12.0]: https://github.com/abrioso/akb-scripts/releases/tag/v2026.12.0
