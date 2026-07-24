# Telegram Antivirus & Group Security Bot

A robust, database-driven Telegram group security bot that manages unallowed text, links, photos, and enforces a 3-warning automated ban policy.

## Features
- **Strict Content Moderation**: Deletes normal text, links, photos, and non-command content sent by regular members instantly.
- **SQLite Persistence**: Stores warning data in `warnings.db` so warnings persist even after bot restarts.
- **3-Warning Auto-Ban**: Automatically kicks and bans users upon reaching 3 warnings.
- **Admin Controls**: `/warnings` and `/reset @user` commands exclusively restricted to group owners and admins.
- **Dual-Environment Support**: Fully compatible with **Termux** (Polling mode) and **Vercel** (Serverless).

---

## Local Setup & Running on Termux

1. **Update and install Python & Git**:
   ```bash
   pkg update && pkg upgrade
   pkg install python git
