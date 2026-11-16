// New file (no stock equivalent): readable message from a frappe-ui error.
// frappe-ui puts the server's msgprint messages on `messages`; a raw response
// carries them JSON-encoded in `_server_messages`. Returns the first one.
import { __ } from "@/translation";

export function parseFrappeErrorMsg(
  error: unknown,
  defaultMessage: string = __("Something went wrong. Please try again later.")
): string {
  if (typeof error === "object" && error !== null) {
    if ("messages" in error) {
      const messages = (error as { messages: unknown[] }).messages;
      if (messages.length > 0) return String(messages[0]);
    } else if ("_server_messages" in error) {
      const serverMessages =
        JSON.parse(
          String((error as { _server_messages: string })._server_messages)
        ) || [];
      const { message = "" } = JSON.parse(serverMessages[0]);
      return message || defaultMessage;
    }
  }
  return defaultMessage;
}
