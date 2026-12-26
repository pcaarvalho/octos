#!/usr/bin/env bash
# usage: run.sh <binary> <label>
set -u
for limit in 256 1024; do
  for n in 1 2; do
    name="$2-$limit-$n"
    root=$(mktemp -d)
    mkdir -p "$root/home" "$root/work"
    printf '{"provider":"local","base_url":"http://127.0.0.1:9090/v1","gateway":{"max_output_tokens":%s}}' "$limit" > "$root/config.json"
    python3 -I .verify/count_proxy.py "$PWD/$name.jsonl" & proxy=$!
    sleep 1
    start=$SECONDS
    (cd "$root/work" && env -i HOME="$root/home" PATH="$PATH" timeout 900 "$1" chat --config "$root/config.json" --data-dir "$root/home/data" --json --message "How many integers from 1 to 5000 are divisible by 6 or 10 but not by 15? Check your answer twice.") > "$name.out" 2> "$name.err"
    code=$?
    kill "$proxy"; wait "$proxy" 2>/dev/null
    echo "=== $name exit=$code seconds=$((SECONDS - start)) chat_requests=$(wc -l < "$name.jsonl" 2>/dev/null || echo 0)"
    cat "$name.jsonl" 2>/dev/null
    head -c 900 "$name.out"; echo
    grep -aiE 'retrying|asking again|nudging|failover|error' "$name.err" | cut -c1-260 | head -20
  done
done
exit 0
