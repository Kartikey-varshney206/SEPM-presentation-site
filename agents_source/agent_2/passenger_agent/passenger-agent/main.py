from agents import handle, MAIN_AGENT_NAME

if __name__ == "__main__":
    print(f"{MAIN_AGENT_NAME} (type 'quit' to exit)")
    while True:
        user = input("\nYou: ")
        if user.lower() in {"quit", "exit"}:
            break
        try:
            print("\nAgent:", handle(user))
        except Exception as e:
            print("\n[Error]", e)
