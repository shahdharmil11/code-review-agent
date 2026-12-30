.PHONY: up down logs ps migrate health clean test

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

ps:
	docker compose ps

migrate:
	docker compose run --rm migrate

health:
	@for port in 8000 8001 8002 8003 8004; do \
		printf "%s " $$port; curl -fsS localhost:$$port/health || printf "down"; echo; \
	done

clean:
	docker compose down -v

# Services share module names (main, models), so each one gets its own run
test:
	@set -e; for svc in $(notdir $(wildcard tests/*)); do \
		[ -d tests/$$svc ] || continue; echo "== $$svc"; \
		(cd tests/$$svc && PYTHONPATH=../../services/$$svc uv run -q --no-project --python 3.11 \
			--with-requirements ../../services/$$svc/requirements.txt \
			--with-requirements ../requirements.txt \
			pytest -q -p no:cacheprovider .); \
	done
