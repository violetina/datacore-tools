# src/castor-tools/token.mk

.PHONY: rotate-tokens
rotate-tokens:
	@echo "Rotating Perifery S3 Tokens..."
	@python3 helpers/refresh_tokens.py

