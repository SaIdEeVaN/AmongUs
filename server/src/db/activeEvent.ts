import { prisma } from './prisma.js';

/** The event this server is running: the newest one. Team codes and zone codes repeat from one event to the next. */
export async function findActiveEventId(): Promise<string | null> {
  const event = await prisma.event.findFirst({ orderBy: { createdAt: 'desc' }, select: { id: true } });
  return event?.id ?? null;
}
