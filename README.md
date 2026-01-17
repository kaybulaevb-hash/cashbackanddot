# Cashback & Giveaway Bot (WB/Ozon)

Production-ready Telegram bot for managing promo/giveaway flows on Wildberries and Ozon.

## Features
- User flow: `/start` → platform → product → step-by-step instructions → screenshot uploads.
- FSM with step-bound submissions (photo or document).
- Stock reservation: reserves 1 item for 30 minutes; expires if not finished.
- Admin chat receives all screenshots + session card.
- Admin inline actions: Approve / Reject / Need more.
- Admin commands: `/stock`, `/setstock <key> <n>`, `/pause <key>`, `/resume <key>`, `/users`, `/ban <tg_id>`.
- PostgreSQL + SQLAlchemy (async) + Alembic migrations.
- Storage: local disk or S3-compatible MinIO.
- Structured logging and basic rate limit (1 msg/sec).

## Requirements
- Docker + docker compose

## Quick start (local)
1. Copy environment example and fill variables:
   ```bash
   cp .env.example .env
   ```
2. Set `BOT_TOKEN` and `ADMIN_CHAT_ID` in `.env`.
3. Start the stack:
   ```bash
   docker compose up --build
   ```

The bot will automatically run migrations on startup.

## Initial data (products + steps)
You can seed example products and steps:
```bash
docker compose exec bot python -m app.seed
```

To add your own data, use SQL:
```sql
INSERT INTO products (key, name, platform, stock, paused)
VALUES
  ('wb_hedgehog', 'Ежовик', 'WB', 100, false),
  ('wb_chlorophyll', 'Хлорофилл', 'WB', 50, false),
  ('ozon_omega', 'Омега', 'Ozon', 25, false);

INSERT INTO steps (product_id, step_order, title, instruction)
VALUES
  (1, 1, 'Открыть карточку товара', 'Перейдите на карточку товара и сделайте скриншот.'),
  (1, 2, 'Добавить в корзину', 'Добавьте товар в корзину и пришлите скрин.');
```

> Important: `step_order` must start from 1 and be consecutive for each product.

## Deployment on VPS
1. Install Docker + docker compose.
2. Upload repository to the server.
3. Create `.env` with required vars.
4. Run:
   ```bash
   docker compose up --build -d
   ```
5. Logs:
   ```bash
   docker compose logs -f bot
   ```

## Environment variables
| Variable | Description |
|---|---|
| `BOT_TOKEN` | Telegram bot token |
| `ADMIN_CHAT_ID` | ID of admin chat/group |
| `DATABASE_URL` | SQLAlchemy URL (asyncpg) |
| `STORAGE_MODE` | `local` or `minio` |
| `MINIO_ENDPOINT` | MinIO/S3 endpoint |
| `MINIO_ACCESS_KEY` | MinIO access key |
| `MINIO_SECRET_KEY` | MinIO secret key |
| `MINIO_BUCKET` | Bucket name |
| `MINIO_SECURE` | `true/false` |

## Notes
- Admin commands work only in `ADMIN_CHAT_ID`.
- If `STORAGE_MODE=minio`, ensure the bucket exists before running.
- Local uploads are saved to `./uploads/<session_id>/` and mounted into the container.
