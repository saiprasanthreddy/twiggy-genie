# Database guide
See the ER diagram in ARCHITECTURE.md and app/db.py for the exact SQLAlchemy definitions. Alembic revision 001 creates seven tables. Revision 002 adds group_carts with host, participant snapshots, invitation digest, expiry, pending approval and revision. The initial migration uses application metadata. Freeze it before adding a second revision.

- users holds a unique nullable email, password hash, revocation version, single current profile/address, cart and revision. Evaluation users have no login credentials.
- restaurants stores city, coordinates, source text, hours, price band, cuisine and availability. dishes uses an indexed foreign key, integer INR, classification, allergen list and spice and price checks.
- previews contains a random key, owner foreign key, revision, snapshot, used flag and epoch expiry. orders has a unique confirmation FK, timestamps, history and frozen snapshot.
- messages stores owner, thread, question and answer including trace. tool_logs records operation, owner, duration and outcome without arguments. Both use integer keys. All tables have created and updated timestamps.

Run python -m alembic upgrade head, then python -m app.db. Import checks keys, counts, nulls, uniqueness and joins, inserts missing IDs and fails on unexpected counts. It does not overwrite existing rows. Use a new migration for source corrections. SQLite is for single-machine demos. PostgreSQL holds row locks across instances. No real customer data is required. Evaluation exports live on disk.