CREATE TABLE sprint1 (
 id TEXT PRIMARY KEY, task TEXT NOT NULL, theta TEXT NOT NULL,
 success INTEGER NOT NULL, collision INTEGER NOT NULL, timeout INTEGER NOT NULL,
 steps INTEGER NOT NULL, score INTEGER NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP
);
--> statement-breakpoint
CREATE INDEX sprint1_rank ON sprint1(task,score DESC,id);
