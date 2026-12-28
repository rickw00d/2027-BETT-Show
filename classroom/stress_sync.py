"""Exercise 50 anonymous sessions in a disposable classroom without model calls."""
import asyncio
import time

import httpx

from tutor_benchmark import local_server, main


async def run():
    async with local_server(main.app) as url, httpx.AsyncClient(
            base_url=url, trust_env=False, timeout=30) as client:
        async def batch(route, payload):
            async def send(i):
                response = await client.post('/api/' + route, json={
                    'session_id': f'simulation-{i:02}', **payload(i)})
                return response.raise_for_status().json()
            return await asyncio.gather(*(send(i) for i in range(1, 51)))

        start = time.perf_counter()
        await batch('hello', lambda i: {})
        await batch('submit', lambda i: {'work': f'x+{i}={i+2}\nx=2'})
        submitted = time.perf_counter()
        headers = {'x-teacher': 'local'}
        state = (await client.get('/api/teacher/state', headers=headers)).raise_for_status().json()
        entries = state['entries']
        if len(entries) != 50 or len({e['student'] for e in entries}) != 50:
            raise RuntimeError('Expected 50 distinct submissions')
        target = next(e for e in entries if e['problem'] == 'x+25=27')
        hint = 'Check your answer by substitution.'
        result = await client.post('/api/teacher/approve', headers=headers,
                                   json={'ids': [target['id']], 'text': hint})
        result.raise_for_status()
        inboxes = await batch('inbox', lambda i: {'sync': True})
        for i, row in enumerate(inboxes, 1):
            if (row['text'] or '') != (hint if i == 25 else ''):
                raise RuntimeError(f'Incorrect delivery for S{i:02}')
        await batch('inbox', lambda i: {'sync': True, 'received': inboxes[i-1].get('receipt')})
        stats = (await client.get('/api/stats')).raise_for_status().json()
        if stats['online'] != 50 or stats['feedback'] != dict(submitted=50, approved=1, received=1):
            raise RuntimeError('Unexpected classroom counters')
        print('PASS: 50 online, 50 submitted, only S25 received feedback, 49 empty inboxes')
        print(f'Join and submit: {submitted-start:.3f}s. Total: {time.perf_counter()-start:.3f}s.')


if __name__ == '__main__':
    asyncio.run(run())
