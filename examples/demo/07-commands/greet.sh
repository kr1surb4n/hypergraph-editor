#!/usr/bin/env bash
# Says hello, a few times.
name="${NAME:-you}"
for number in 1 2 3; do
    echo "$number. Hello, $name"
    sleep 0.3
done
