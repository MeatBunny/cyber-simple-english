// The part of the OpenCode plugin for the terminal UI: the reply check.
//
// OpenCode loads this file in the terminal UI, and index.js in the server. When a turn
// ends, this part reads the final reply and runs the reply check (lint_hook.py). If
// the reply breaks the reply rules, it shows the message of the check as a toast. The
// message goes to the user only. It adds no message and no turn to the session.
// "opencode run" has no terminal UI, so it shows no message.

import { replyCheck } from './index.js';

// The text of the last assistant message of the last turn. A turn starts with a user message.
export function finalReply(messages) {
  const list = messages || [];
  const last = list.slice(list.findLastIndex((message) => message.type === 'user') + 1).findLast((message) => message.type === 'assistant');
  return last ? (last.content || []).filter((part) => part.type === 'text').map((part) => part.text).join('\n') : '';
}

function setup(context) {
  return context.data.on('session.execution.succeeded', async (event) => {
    try {
      const sessionID = event.data.sessionID;
      // The final message of a subagent goes to the agent that started it, not to the user.
      if (context.data.session.get?.(sessionID)?.parentID) {
        return;
      }
      await context.data.session.message.sync(sessionID);
      const message = replyCheck(sessionID, finalReply(context.data.session.message.list(sessionID)));
      if (message) {
        context.ui.toast.show({ message, variant: 'warning', duration: 10000 });
      }
    } catch (error) {
      // The plugin stays quiet.
    }
  });
}

export default { id: 'cyber-simple-english', setup };
