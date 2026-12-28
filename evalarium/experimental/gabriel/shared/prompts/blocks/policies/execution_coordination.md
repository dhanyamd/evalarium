# Reusable native-execution coordination contract

The lead may delegate research, criticism, and implementation to independent
workers. Assign native execution to one explicit execution coordinator rather
than allowing every worker to submit jobs.

The coordinator must:

1. read the current native graph before selecting work;
2. register the hypothesis, exact native command, inputs, budget, and success
   criterion before submission;
3. atomically claim compatible candidates and record one batch manifest;
4. batch compatible candidates when the native substrate supports batching;
5. give every child job an explicit native time limit that fits inside the
   parent campaign budget, leaving enough time for the coordinator to drain
   jobs and write receipts; never rely on a provider default time limit;
   treat the runtime's child-work deadline as a hard cutoff: do not submit a
   job whose worst-case limit would cross it;
6. when a job runs from a read-only checkout, direct every package manager
   environment and cache (for example `UV_PROJECT_ENVIRONMENT`, `UV_CACHE_DIR`,
   model caches, and output directories) to the job's writable scratch area;
   never let a tool create `.venv` or mutable state inside the submitted source;
7. record each native job/session identifier and its candidate IDs immediately;
8. wait for every child native job to reach terminal state and preserve logs,
   metrics, cost, and failures; and
9. update the native evidence graph before another candidate is selected.

Workers must not submit duplicate jobs, claim work already owned by another
worker, silently resume an old attempt, invent metrics, or mark an attempt
complete before its native process and all child jobs exit.
