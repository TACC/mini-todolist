# mini-todolist

A minimal todo list CLI that stores items in a CSV file (`~/.mini-todolist.csv` by default).

## Usage

```sh
uv run mini-todolist add "Write slides" --priority high   # priority: high|medium|low (default low)
uv run mini-todolist list                                 # sorted high -> medium -> low
uv run mini-todolist priority 2 medium                    # change priority of item #2
uv run mini-todolist done 1                               # mark item #1 done
uv run mini-todolist reopen 1                             # mark item #1 open again
uv run mini-todolist --path ./todos.csv list              # use a different CSV file
```
