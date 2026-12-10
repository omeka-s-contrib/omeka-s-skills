# Disposable PHP image with a line-coverage driver, used only by tests/integration/test_mutation_fixtures.py.
# Every base image is pinned by tag AND digest so the regression test does not drift. To move to newer
# versions, change the pins together, regenerate tests/fixtures/mutation/php-module/composer.lock and
# re-run `make integration-mutation`. Newer Infection/PHPUnit are tried separately (see the test docstring).
FROM php:8.3.37-cli-trixie@sha256:a59cecda6bd7ba9b117d3f1047963fdd6e04f8a87012401831ef3caf44324f9a
COPY --from=ghcr.io/mlocati/php-extension-installer:2.13.4@sha256:584fcc217b94a10187367552f6571cd8680ee4bf22bd752f1087a7d55e35e7de /usr/bin/install-php-extensions /usr/local/bin/
RUN install-php-extensions pcov-1.0.12 zip \
    && apt-get update -qq && apt-get install -y -qq --no-install-recommends git unzip \
    && rm -rf /var/lib/apt/lists/*
COPY --from=composer:2.11.3@sha256:faffbcaa22e8687143d4d26d474105f78a9ab13cd2835e3292b52d2768d75e50 /usr/bin/composer /usr/local/bin/composer
