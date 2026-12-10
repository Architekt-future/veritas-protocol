import assert from 'node:assert/strict';
import { appendFileSync, readFileSync } from 'node:fs';

// Credential-free receiver. It derives its receipt from reading stdin, not
// from the sender's journal, and commits it before simulating a lost reply.
assert.equal(process.argv.length,3);
const {key,drop,reply}=JSON.parse(readFileSync(0,'utf8'));
assert.match(key,/^(count|message):[a-z0-9_-]+$/);
appendFileSync(process.argv[2],key+'\n',{flush:true});
if(!drop) console.log(JSON.stringify(reply));
