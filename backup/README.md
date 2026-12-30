# Off-GitHub backups

Every day `.github/workflows/backup.yml` packs the private player and price history (every branch of
SimplyAustinYT/lolas-history as a git bundle, plus its monthly archive releases), locks it with
[age](https://age-encryption.org) for the public key in `recipient.txt`, and keeps three copies:

1. the private lolas-history repo, release `backup-latest` (today's copy) and one per month, `backup-YYYY-MM`
   (that month's first backup, never overwritten);
2. Cloudflare R2, bucket `lolas-backups`: `daily/` (each day, deleted by R2 after 14 days) and `monthly/` (kept
   13 months), about 27 copies in all, inside R2's free 10 GB;
3. Google Drive, folder "LOLAS backups" (copied there by a monthly scheduled task).

The key that unlocks them is NOT in GitHub or Cloudflare. It is in the owner's Google Drive, in the separate
folder "LOLAS backup key (private - keep separate)", and in their own safe place.

To restore: `age -d -i <key file> lolas-history-backup-*.tar.gz.age | tar -xz`, then
`git clone pack/lolas-history.bundle lolas-history` (all branches are in the bundle).
