# Connection pools for database clients

Opening a TCP connection and authenticating for every query is expensive. A pool keeps connections open and hands them out. In our service the median request fell from 41 ms to 9 ms, measured over one day with 200 requests per second.

Rules that worked for us:

- Size the pool by the number of database cores, not by the number of web workers.
- Set a maximum lifetime, so that a failover does not leave dead sockets behind.
- Prepare statements once for each connection.
- Send small inserts in batches. Batches of 100 rows gave 6x faster inserts.

License: CC BY 4.0
