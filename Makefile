.PHONY: up down logs ps migrate health clean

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
