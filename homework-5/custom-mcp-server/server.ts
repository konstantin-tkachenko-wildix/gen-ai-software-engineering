import { FastMCP } from 'fastmcp';
import { z } from 'zod';
import { readFileSync } from 'fs';
import { join, dirname } from 'path';
import { fileURLToPath } from 'url';

const __dirname = dirname(fileURLToPath(import.meta.url));

/**
 * Lorem Ipsum MCP Server
 *
 * Exposes one Resource and one Tool for reading lorem ipsum text.
 *
 * Resources vs Tools:
 * - Resources are URI-addressable data sources that Claude reads passively,
 *   similar to a file or an API endpoint. They are identified by a URI and
 *   Claude can browse or read them without explicit instruction.
 * - Tools are named actions that Claude explicitly invokes to perform an
 *   operation. They accept structured parameters and return a result.
 *   Claude calls a tool when it decides an action needs to happen.
 */

const server = new FastMCP({ name: 'lorem-ipsum-server', version: '1.0.0' });

function readWords(wordCount: number): string {
  const text = readFileSync(join(__dirname, 'lorem-ipsum.md'), 'utf-8');
  const words = text.split(/\s+/).filter(Boolean);
  return words.slice(0, wordCount).join(' ');
}

// Resource: passive URI-addressable data source. Returns the first 30 words.
server.addResource({
  uri: 'lorem://content',
  name: 'Lorem Ipsum Content',
  description:
    'Reads from lorem-ipsum.md. Resources are URI-addressable data sources Claude reads passively.',
  mimeType: 'text/plain',
  load: async () => ({ text: readWords(30) }),
});

// Tool: named action Claude explicitly invokes with a word_count parameter.
server.addTool({
  name: 'read',
  description:
    'Returns the first word_count words from lorem-ipsum.md. Tools are named actions Claude calls to perform operations.',
  parameters: z.object({
    word_count: z
      .number()
      .int()
      .positive()
      .default(30)
      .describe('Number of words to return (default: 30)'),
  }),
  execute: async ({ word_count }) => readWords(word_count),
});

server.start({ transportType: 'stdio' });
