import { PrismaClient, ZoneCode } from '@prisma/client';

const prisma = new PrismaClient();

const ZONES: { code: ZoneCode; name: string }[] = [
  { code: 'A', name: 'Zone A — Reactor Core' },
  { code: 'B', name: 'Zone B — Navigation Deck' },
  { code: 'C', name: 'Zone C — MedBay Lab' },
  { code: 'D', name: 'Zone D — Communications' },
  { code: 'E', name: 'Zone E — Electrical Bay' },
];

const ROUNDS = [
  {
    roundNumber: 1,
    title: 'System Boot',
    description: 'Learn the application and resolve basic syntax or functionality errors.',
  },
  {
    roundNumber: 2,
    title: 'Hidden Sabotage',
    description: 'Investigate logic defects and separate ordinary bugs from deliberate changes.',
  },
  {
    roundNumber: 3,
    title: 'Suspicion Rising',
    description: 'Validate fixes, compare zone observations, and connect earlier clues.',
  },
  {
    roundNumber: 4,
    title: 'Critical Breakdown',
    description: 'Debug interconnected components while Impostors attempt to stay hidden.',
  },
  {
    roundNumber: 5,
    title: 'Final Showdown',
    description: 'Complete the final challenge, decode the last clue, vote, and reveal roles.',
  },
];

async function main() {
  const event = await prisma.event.upsert({
    where: { slug: 'among-us-2026' },
    update: {},
    create: {
      slug: 'among-us-2026',
      title: 'AMONG US',
      tagline: 'Code. Confuse. Detect. Dominate.',
      status: 'DRAFT',
      minParticipants: 100,
      maxParticipants: 120,
      minTeams: 50,
      maxTeams: 60,
      membersPerTeam: 2,
      zoneCount: 5,
      teamsPerZoneMax: 12,
      totalRounds: 5,
      totalDurationMinutes: 190,
      prizePoolInr: 10000,
      firstPrizeInr: 5000,
      secondPrizeInr: 3000,
      thirdPrizeInr: 2000,
      crewmatesPerZone: 8,
      impostorsPerZone: 4,
      fixPoints: 80,
      sabotagePoints: 100,
      correctVotePoints: 60,
      survivalBonus: 50,
      crewmateRoundBonus: 20,
    },
  });

  for (const zone of ZONES) {
    await prisma.gameZone.upsert({
      where: { eventId_code: { eventId: event.id, code: zone.code } },
      update: { name: zone.name },
      create: {
        eventId: event.id,
        code: zone.code,
        name: zone.name,
        capacity: 12,
      },
    });
  }

  for (const r of ROUNDS) {
    await prisma.round.upsert({
      where: { eventId_roundNumber: { eventId: event.id, roundNumber: r.roundNumber } },
      update: { title: r.title, description: r.description },
      create: {
        eventId: event.id,
        roundNumber: r.roundNumber,
        title: r.title,
        description: r.description,
        codingMinutes: 22,
        clueMinutes: 3,
        votingMinutes: 5,
      },
    });
  }

  console.log(`Seeded event "${event.slug}" with 5 zones and 5 rounds.`);
}

main()
  .catch((err) => {
    console.error('Seed failed:', err);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
