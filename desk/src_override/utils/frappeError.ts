// New file (no stock equivalent): readable message from a frappe-ui error.
/**
 * Extracts a human-readable message from a FrappeResponseError thrown by frappe-ui.
 *
 * frappe-ui parses the server's `errors` array and constructs an Error with:
 *   message = "<ExcType>: <human description>"  (or "<ExcType> (Traceback)" when no description)
 *   type    = the exception class name
 *
 * We strip the leading "<Type>: " prefix so only the description is shown.
 */
export function parseFrappeErrorMsg(error: unknown, defaultMessage: string = "Something went wrong. Please try again later."): string {
  if (typeof error === "object" && error !== null) {
    if ("messages" in error) {
      const messages = (error as { messages: unknown[] }).messages;
      if (messages.length > 0) return String(messages[0]);
    } else if ("_server_messages" in error) {
      const errorArr = JSON.parse(String((error as { _server_messages: string })._server_messages)) || [];
      const {message = ''} = JSON.parse(errorArr[0]);
      return message || defaultMessage;
    }
  }
  return defaultMessage;
}
