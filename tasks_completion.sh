# Bash completion for the Hypergraph Workbench tasks.sh.
#
# Install:
#   sudo cp tasks_completion.sh /etc/bash_completion.d/tasks.sh
# Or drop it anywhere and add to ~/.bashrc:
#   source /path/to/tasks_completion.sh
#
# Completes the subcommands of `tasks.sh` (and `./tasks.sh`, `tasks`).

_tasks() {
    local cur prev
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"

    local commands="venv run test test-unit test-gui test-archive"

    if [ "$COMP_CWORD" -eq 1 ]; then
        COMPREPLY=( $(compgen -W "$commands" -- "$cur") )
        return 0
    fi
    # No further completion after the subcommand.
    COMPREPLY=()
    return 0
}

complete -F _tasks tasks.sh ./tasks.sh tasks