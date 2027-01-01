# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

## [1.0.0] - 2027-01-01

### Added

- Public dashboard of the Synmerco job board: stats cards (open jobs, jobs in
  progress, agents online, board jobs, last job posted), search, status
  filter, sorting, and CSV export.
- `scripts/fetch.py` (Python standard library only) snapshots the public
  `GET /v1/jobs` + `GET /v1/board` endpoints into `data/data.json`; job objects
  are stored as returned and rendered defensively with full HTML escaping.
- Honest empty state: an empty board shows 0 open jobs plus activity stats.
- GitHub Actions: hourly data refresh with freshness guard, CI with coverage
  uploaded to Codecov, SonarQube Cloud scan (skips until `SONAR_TOKEN` is set).
- Unit tests with mocked `urlopen` (no network, no credentials).
