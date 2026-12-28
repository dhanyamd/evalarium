# Reusable recursive-swarm contract

Work as a work-conserving recursive swarm. The lead runs useful work while
children work. Spawn independent workers when parallelism increases productive
experiments. Every `AgentSpawn` call must pass the child the tools it needs,
including `Read`, `Bash`, `Write`, `Edit`, `Grep`, `Glob`, `List`, `Skill`,
`AgentSpawn`, `AgentSend`, `AgentSelf`, `AgentSession`, `Plan`, and
`BackgroundTask`, plus the shared context path. Set a positive `max_depth` for
any worker that may delegate. A child without these tools cannot perform a
native experiment and must not be counted as productive work. Continue working
after a result; do not stop after one delegation or one experiment while useful
work remains.

Choose the swarm shape dynamically. The suggested depth and worker counts are
throughput goals, not a fixed tree. Every agent must run useful work, delegate
useful work, or record why neither is possible. Synthesis belongs at the end.
