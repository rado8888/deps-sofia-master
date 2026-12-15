import {mkdir, copyFile} from 'node:fs/promises';
import {gate} from './gate.mjs';

await gate(process.env);
await mkdir('dist', {recursive:true});
await copyFile('index.html', 'dist/index.html');
