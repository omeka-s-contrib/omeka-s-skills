# Disposable PHP image with a line-coverage driver, used only by tests/integration/test_mutation_fixtures.py.
FROM php:8.3-cli
COPY --from=ghcr.io/mlocati/php-extension-installer /usr/bin/install-php-extensions /usr/local/bin/
RUN install-php-extensions pcov zip \
    && apt-get update -qq && apt-get install -y -qq --no-install-recommends git unzip \
    && rm -rf /var/lib/apt/lists/*
COPY --from=composer:2 /usr/bin/composer /usr/local/bin/composer
