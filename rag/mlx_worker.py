"""One-shot private MLX worker. Never print prompts or file paths."""
import json
import sys


def main():
    from mlx_lm import load, generate
    request = json.load(sys.stdin)
    model, tokenizer = load(request["model"], adapter_path=request["adapter"])
    prompt = tokenizer.apply_chat_template(request["messages"], add_generation_prompt=True)
    if len(prompt) > 8192:
        raise ValueError("Prompt quá dài.")
    result = generate(model, tokenizer, prompt=prompt, max_tokens=400, verbose=False)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
