
-- CreateEnum
CREATE TYPE "AccountRole" AS ENUM ('ADMIN', 'MODERATOR', 'PARTICIPANT');

-- CreateEnum
CREATE TYPE "EventStatus" AS ENUM ('DRAFT', 'REGISTRATION_OPEN', 'LIVE', 'PAUSED', 'COMPLETED');

-- CreateEnum
CREATE TYPE "ZoneCode" AS ENUM ('A', 'B', 'C', 'D', 'E');

-- CreateEnum
CREATE TYPE "GamePhase" AS ENUM ('LOBBY', 'ROLE_REVEAL', 'CODING', 'CLUE_REVEAL', 'VOTING', 'ELIMINATION', 'LEADERBOARD');

-- CreateEnum
CREATE TYPE "ZoneStatus" AS ENUM ('WAITING', 'ACTIVE', 'PAUSED', 'COMPLETED');

-- CreateEnum
CREATE TYPE "SecretRole" AS ENUM ('CREWMATE', 'IMPOSTOR');

-- CreateEnum
CREATE TYPE "RoundStatus" AS ENUM ('UPCOMING', 'CODING', 'CLUE_REVEAL', 'VOTING', 'COMPLETED');

-- CreateEnum
CREATE TYPE "SubmissionStatus" AS ENUM ('QUEUED_FOR_SANDBOX', 'PASSED', 'PARTIAL', 'FAILED', 'REJECTED');

-- CreateEnum
CREATE TYPE "SabotageStatus" AS ENUM ('PENDING', 'APPROVED', 'REJECTED', 'REVERTED');

-- CreateEnum
CREATE TYPE "SnapshotType" AS ENUM ('BASELINE', 'SABOTAGED', 'RESTORED');

-- CreateEnum
CREATE TYPE "EliminationOutcome" AS ENUM ('ELIMINATED', 'NO_ELIMINATION_TIE', 'NO_ELIMINATION_INSUFFICIENT');

-- CreateEnum
CREATE TYPE "ScoreCategory" AS ENUM ('BUG_FIX', 'APPROVED_SABOTAGE', 'CORRECT_VOTE', 'ROUND_SURVIVAL', 'MANUAL_ADJUSTMENT');

-- CreateEnum
CREATE TYPE "ActivityType" AS ENUM ('INFO', 'AUTH', 'ROLE_ASSIGNMENT', 'SUBMISSION', 'SABOTAGE', 'CLUE', 'VOTE', 'ELIMINATION', 'ADMIN', 'SECURITY');

-- CreateTable
CREATE TABLE "User" (
    "id" TEXT NOT NULL,
    "email" TEXT NOT NULL,
    "username" TEXT NOT NULL,
    "passwordHash" TEXT NOT NULL,
    "accountRole" "AccountRole" NOT NULL DEFAULT 'PARTICIPANT',
    "isActive" BOOLEAN NOT NULL DEFAULT true,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "User_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Administrator" (
    "id" TEXT NOT NULL,
    "userId" TEXT NOT NULL,
    "displayName" TEXT NOT NULL,
    "permissionLevel" TEXT NOT NULL DEFAULT 'SUPER_ADMIN',
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Administrator_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Moderator" (
    "id" TEXT NOT NULL,
    "userId" TEXT NOT NULL,
    "displayName" TEXT NOT NULL,
    "badgeCode" TEXT NOT NULL,
    "assignedZone" "ZoneCode",
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Moderator_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Event" (
    "id" TEXT NOT NULL,
    "slug" TEXT NOT NULL,
    "title" TEXT NOT NULL DEFAULT 'AMONG US',
    "tagline" TEXT NOT NULL DEFAULT 'Code. Confuse. Detect. Dominate.',
    "status" "EventStatus" NOT NULL DEFAULT 'DRAFT',
    "minParticipants" INTEGER NOT NULL DEFAULT 100,
    "maxParticipants" INTEGER NOT NULL DEFAULT 120,
    "minTeams" INTEGER NOT NULL DEFAULT 50,
    "maxTeams" INTEGER NOT NULL DEFAULT 60,
    "membersPerTeam" INTEGER NOT NULL DEFAULT 2,
    "zoneCount" INTEGER NOT NULL DEFAULT 5,
    "teamsPerZoneMax" INTEGER NOT NULL DEFAULT 12,
    "totalRounds" INTEGER NOT NULL DEFAULT 5,
    "totalDurationMinutes" INTEGER NOT NULL DEFAULT 190,
    "prizePoolInr" INTEGER NOT NULL DEFAULT 10000,
    "firstPrizeInr" INTEGER NOT NULL DEFAULT 5000,
    "secondPrizeInr" INTEGER NOT NULL DEFAULT 3000,
    "thirdPrizeInr" INTEGER NOT NULL DEFAULT 2000,
    "crewmatesPerZone" INTEGER NOT NULL DEFAULT 9,
    "impostorsPerZone" INTEGER NOT NULL DEFAULT 3,
    "fixPoints" INTEGER NOT NULL DEFAULT 10,
    "sabotagePoints" INTEGER NOT NULL DEFAULT 20,
    "correctVotePoints" INTEGER NOT NULL DEFAULT 20,
    "survivalBonus" INTEGER NOT NULL DEFAULT 20,
    "crewmateRoundBonus" INTEGER NOT NULL DEFAULT 5,
    "activeRoundNumber" INTEGER NOT NULL DEFAULT 1,
    "winnerAnnounced" BOOLEAN NOT NULL DEFAULT false,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Event_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "GameZone" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "code" "ZoneCode" NOT NULL,
    "name" TEXT NOT NULL,
    "capacity" INTEGER NOT NULL DEFAULT 12,
    "moderatorId" TEXT,
    "status" "ZoneStatus" NOT NULL DEFAULT 'WAITING',
    "currentPhase" "GamePhase" NOT NULL DEFAULT 'LOBBY',
    "activeRoundNumber" INTEGER NOT NULL DEFAULT 1,
    "timerSeconds" INTEGER NOT NULL DEFAULT 1320,
    "timerRunning" BOOLEAN NOT NULL DEFAULT false,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "GameZone_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Team" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "teamCode" TEXT NOT NULL,
    "name" TEXT NOT NULL,
    "college" TEXT NOT NULL,
    "contactEmail" TEXT NOT NULL,
    "contactPhone" TEXT NOT NULL,
    "accessCodeHash" TEXT NOT NULL,
    "suitColor" TEXT NOT NULL DEFAULT 'cyan',
    "isReady" BOOLEAN NOT NULL DEFAULT false,
    "isEliminated" BOOLEAN NOT NULL DEFAULT false,
    "eliminatedRound" INTEGER,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "Team_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Participant" (
    "id" TEXT NOT NULL,
    "userId" TEXT NOT NULL,
    "teamId" TEXT NOT NULL,
    "slotNumber" INTEGER NOT NULL,
    "fullName" TEXT NOT NULL,
    "email" TEXT NOT NULL,
    "phone" TEXT,
    "handle" TEXT NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Participant_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "SecretRoleAssignment" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "teamId" TEXT NOT NULL,
    "role" "SecretRole" NOT NULL,
    "assignedByUserId" TEXT,
    "assignedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "revealedToTeamAt" TIMESTAMP(3),

    CONSTRAINT "SecretRoleAssignment_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Round" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "roundNumber" INTEGER NOT NULL,
    "title" TEXT NOT NULL,
    "description" TEXT NOT NULL,
    "codingMinutes" INTEGER NOT NULL DEFAULT 22,
    "clueMinutes" INTEGER NOT NULL DEFAULT 3,
    "votingMinutes" INTEGER NOT NULL DEFAULT 5,
    "status" "RoundStatus" NOT NULL DEFAULT 'UPCOMING',
    "startedAt" TIMESTAMP(3),
    "endedAt" TIMESTAMP(3),
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Round_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "CodingChallenge" (
    "id" TEXT NOT NULL,
    "roundId" TEXT NOT NULL,
    "title" TEXT NOT NULL,
    "moduleName" TEXT NOT NULL,
    "problemStatement" TEXT NOT NULL,
    "objectivesJson" JSONB NOT NULL,
    "starterFilesJson" JSONB NOT NULL,
    "testSpecJson" JSONB NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "CodingChallenge_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "CodeSubmission" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "roundId" TEXT NOT NULL,
    "teamId" TEXT NOT NULL,
    "filesPayload" JSONB NOT NULL,
    "executionStatus" "SubmissionStatus" NOT NULL DEFAULT 'QUEUED_FOR_SANDBOX',
    "passedTests" INTEGER NOT NULL DEFAULT 0,
    "totalTests" INTEGER NOT NULL DEFAULT 0,
    "pointsAwarded" INTEGER NOT NULL DEFAULT 0,
    "sandboxReport" TEXT,
    "submittedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "CodeSubmission_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "SabotageRequest" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "roundId" TEXT NOT NULL,
    "teamId" TEXT NOT NULL,
    "missionType" TEXT NOT NULL,
    "targetFile" TEXT NOT NULL,
    "proposedPatch" TEXT NOT NULL,
    "status" "SabotageStatus" NOT NULL DEFAULT 'PENDING',
    "reviewedByModeratorId" TEXT,
    "moderatorNote" TEXT,
    "submittedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,
    "reviewedAt" TIMESTAMP(3),

    CONSTRAINT "SabotageRequest_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "CodeSnapshot" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "roundId" TEXT NOT NULL,
    "snapshotType" "SnapshotType" NOT NULL,
    "filesStateJson" JSONB NOT NULL,
    "checksum" TEXT NOT NULL,
    "createdByUserId" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "CodeSnapshot_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Clue" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "roundId" TEXT NOT NULL,
    "sourceSabotageId" TEXT,
    "clueText" TEXT NOT NULL,
    "diffSummaryJson" JSONB,
    "isRevealed" BOOLEAN NOT NULL DEFAULT false,
    "revealedAt" TIMESTAMP(3),
    "publishedByUserId" TEXT,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Clue_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Vote" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "roundId" TEXT NOT NULL,
    "voterTeamId" TEXT NOT NULL,
    "targetTeamId" TEXT,
    "isSkip" BOOLEAN NOT NULL DEFAULT false,
    "castAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Vote_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Elimination" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "roundId" TEXT NOT NULL,
    "eliminatedTeamId" TEXT,
    "revealedRole" "SecretRole",
    "outcome" "EliminationOutcome" NOT NULL,
    "reason" TEXT NOT NULL,
    "totalActiveVoters" INTEGER NOT NULL,
    "totalVotesCast" INTEGER NOT NULL,
    "topVoteCount" INTEGER NOT NULL DEFAULT 0,
    "tallyJson" JSONB NOT NULL,
    "resolvedAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Elimination_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "Score" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "teamId" TEXT NOT NULL,
    "roundId" TEXT,
    "category" "ScoreCategory" NOT NULL,
    "points" INTEGER NOT NULL,
    "reason" TEXT NOT NULL,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "Score_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "LeaderboardEntry" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT NOT NULL,
    "teamId" TEXT NOT NULL,
    "totalScore" INTEGER NOT NULL DEFAULT 0,
    "fixesCompleted" INTEGER NOT NULL DEFAULT 0,
    "sabotagesApproved" INTEGER NOT NULL DEFAULT 0,
    "correctVotes" INTEGER NOT NULL DEFAULT 0,
    "roundsSurvived" INTEGER NOT NULL DEFAULT 0,
    "rankOverall" INTEGER,
    "rankInZone" INTEGER,
    "prizeTier" TEXT,
    "prizeAmountInr" INTEGER NOT NULL DEFAULT 0,
    "updatedAt" TIMESTAMP(3) NOT NULL,

    CONSTRAINT "LeaderboardEntry_pkey" PRIMARY KEY ("id")
);

-- CreateTable
CREATE TABLE "ActivityLog" (
    "id" TEXT NOT NULL,
    "eventId" TEXT NOT NULL,
    "zoneId" TEXT,
    "actorUserId" TEXT,
    "actorTeamId" TEXT,
    "logType" "ActivityType" NOT NULL,
    "message" TEXT NOT NULL,
    "metadata" JSONB,
    "createdAt" TIMESTAMP(3) NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT "ActivityLog_pkey" PRIMARY KEY ("id")
);

-- CreateIndex
CREATE UNIQUE INDEX "User_email_key" ON "User"("email");

-- CreateIndex
CREATE UNIQUE INDEX "User_username_key" ON "User"("username");

-- CreateIndex
CREATE INDEX "User_accountRole_idx" ON "User"("accountRole");

-- CreateIndex
CREATE UNIQUE INDEX "Administrator_userId_key" ON "Administrator"("userId");

-- CreateIndex
CREATE UNIQUE INDEX "Moderator_userId_key" ON "Moderator"("userId");

-- CreateIndex
CREATE UNIQUE INDEX "Moderator_badgeCode_key" ON "Moderator"("badgeCode");

-- CreateIndex
CREATE UNIQUE INDEX "Event_slug_key" ON "Event"("slug");

-- CreateIndex
CREATE INDEX "GameZone_eventId_idx" ON "GameZone"("eventId");

-- CreateIndex
CREATE UNIQUE INDEX "GameZone_eventId_code_key" ON "GameZone"("eventId", "code");

-- CreateIndex
CREATE INDEX "Team_eventId_zoneId_idx" ON "Team"("eventId", "zoneId");

-- CreateIndex
CREATE UNIQUE INDEX "Team_eventId_teamCode_key" ON "Team"("eventId", "teamCode");

-- CreateIndex
CREATE UNIQUE INDEX "Participant_userId_key" ON "Participant"("userId");

-- CreateIndex
CREATE INDEX "Participant_teamId_idx" ON "Participant"("teamId");

-- CreateIndex
CREATE UNIQUE INDEX "Participant_teamId_slotNumber_key" ON "Participant"("teamId", "slotNumber");

-- CreateIndex
CREATE UNIQUE INDEX "SecretRoleAssignment_teamId_key" ON "SecretRoleAssignment"("teamId");

-- CreateIndex
CREATE INDEX "SecretRoleAssignment_eventId_zoneId_idx" ON "SecretRoleAssignment"("eventId", "zoneId");

-- CreateIndex
CREATE UNIQUE INDEX "SecretRoleAssignment_eventId_teamId_key" ON "SecretRoleAssignment"("eventId", "teamId");

-- CreateIndex
CREATE UNIQUE INDEX "Round_eventId_roundNumber_key" ON "Round"("eventId", "roundNumber");

-- CreateIndex
CREATE UNIQUE INDEX "CodingChallenge_roundId_key" ON "CodingChallenge"("roundId");

-- CreateIndex
CREATE INDEX "CodeSubmission_eventId_zoneId_roundId_idx" ON "CodeSubmission"("eventId", "zoneId", "roundId");

-- CreateIndex
CREATE INDEX "CodeSubmission_teamId_roundId_idx" ON "CodeSubmission"("teamId", "roundId");

-- CreateIndex
CREATE INDEX "SabotageRequest_eventId_zoneId_roundId_status_idx" ON "SabotageRequest"("eventId", "zoneId", "roundId", "status");

-- CreateIndex
CREATE INDEX "CodeSnapshot_eventId_zoneId_roundId_idx" ON "CodeSnapshot"("eventId", "zoneId", "roundId");

-- CreateIndex
CREATE INDEX "Clue_eventId_zoneId_roundId_idx" ON "Clue"("eventId", "zoneId", "roundId");

-- CreateIndex
CREATE INDEX "Vote_eventId_zoneId_roundId_idx" ON "Vote"("eventId", "zoneId", "roundId");

-- CreateIndex
CREATE UNIQUE INDEX "Vote_roundId_zoneId_voterTeamId_key" ON "Vote"("roundId", "zoneId", "voterTeamId");

-- CreateIndex
CREATE INDEX "Elimination_eventId_zoneId_idx" ON "Elimination"("eventId", "zoneId");

-- CreateIndex
CREATE UNIQUE INDEX "Elimination_roundId_zoneId_key" ON "Elimination"("roundId", "zoneId");

-- CreateIndex
CREATE INDEX "Score_eventId_teamId_idx" ON "Score"("eventId", "teamId");

-- CreateIndex
CREATE INDEX "Score_eventId_zoneId_idx" ON "Score"("eventId", "zoneId");

-- CreateIndex
CREATE UNIQUE INDEX "LeaderboardEntry_teamId_key" ON "LeaderboardEntry"("teamId");

-- CreateIndex
CREATE INDEX "LeaderboardEntry_eventId_totalScore_idx" ON "LeaderboardEntry"("eventId", "totalScore" DESC);

-- CreateIndex
CREATE UNIQUE INDEX "LeaderboardEntry_eventId_teamId_key" ON "LeaderboardEntry"("eventId", "teamId");

-- CreateIndex
CREATE INDEX "ActivityLog_eventId_createdAt_idx" ON "ActivityLog"("eventId", "createdAt" DESC);

-- CreateIndex
CREATE INDEX "ActivityLog_zoneId_idx" ON "ActivityLog"("zoneId");

-- AddForeignKey
ALTER TABLE "Administrator" ADD CONSTRAINT "Administrator_userId_fkey" FOREIGN KEY ("userId") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Moderator" ADD CONSTRAINT "Moderator_userId_fkey" FOREIGN KEY ("userId") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "GameZone" ADD CONSTRAINT "GameZone_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "GameZone" ADD CONSTRAINT "GameZone_moderatorId_fkey" FOREIGN KEY ("moderatorId") REFERENCES "Moderator"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Team" ADD CONSTRAINT "Team_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Team" ADD CONSTRAINT "Team_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE RESTRICT ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Participant" ADD CONSTRAINT "Participant_userId_fkey" FOREIGN KEY ("userId") REFERENCES "User"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Participant" ADD CONSTRAINT "Participant_teamId_fkey" FOREIGN KEY ("teamId") REFERENCES "Team"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SecretRoleAssignment" ADD CONSTRAINT "SecretRoleAssignment_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SecretRoleAssignment" ADD CONSTRAINT "SecretRoleAssignment_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SecretRoleAssignment" ADD CONSTRAINT "SecretRoleAssignment_teamId_fkey" FOREIGN KEY ("teamId") REFERENCES "Team"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SecretRoleAssignment" ADD CONSTRAINT "SecretRoleAssignment_assignedByUserId_fkey" FOREIGN KEY ("assignedByUserId") REFERENCES "User"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Round" ADD CONSTRAINT "Round_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CodingChallenge" ADD CONSTRAINT "CodingChallenge_roundId_fkey" FOREIGN KEY ("roundId") REFERENCES "Round"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CodeSubmission" ADD CONSTRAINT "CodeSubmission_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CodeSubmission" ADD CONSTRAINT "CodeSubmission_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CodeSubmission" ADD CONSTRAINT "CodeSubmission_roundId_fkey" FOREIGN KEY ("roundId") REFERENCES "Round"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CodeSubmission" ADD CONSTRAINT "CodeSubmission_teamId_fkey" FOREIGN KEY ("teamId") REFERENCES "Team"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SabotageRequest" ADD CONSTRAINT "SabotageRequest_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SabotageRequest" ADD CONSTRAINT "SabotageRequest_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SabotageRequest" ADD CONSTRAINT "SabotageRequest_roundId_fkey" FOREIGN KEY ("roundId") REFERENCES "Round"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SabotageRequest" ADD CONSTRAINT "SabotageRequest_teamId_fkey" FOREIGN KEY ("teamId") REFERENCES "Team"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "SabotageRequest" ADD CONSTRAINT "SabotageRequest_reviewedByModeratorId_fkey" FOREIGN KEY ("reviewedByModeratorId") REFERENCES "Moderator"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CodeSnapshot" ADD CONSTRAINT "CodeSnapshot_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CodeSnapshot" ADD CONSTRAINT "CodeSnapshot_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CodeSnapshot" ADD CONSTRAINT "CodeSnapshot_roundId_fkey" FOREIGN KEY ("roundId") REFERENCES "Round"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "CodeSnapshot" ADD CONSTRAINT "CodeSnapshot_createdByUserId_fkey" FOREIGN KEY ("createdByUserId") REFERENCES "User"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Clue" ADD CONSTRAINT "Clue_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Clue" ADD CONSTRAINT "Clue_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Clue" ADD CONSTRAINT "Clue_roundId_fkey" FOREIGN KEY ("roundId") REFERENCES "Round"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Clue" ADD CONSTRAINT "Clue_sourceSabotageId_fkey" FOREIGN KEY ("sourceSabotageId") REFERENCES "SabotageRequest"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Clue" ADD CONSTRAINT "Clue_publishedByUserId_fkey" FOREIGN KEY ("publishedByUserId") REFERENCES "User"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Vote" ADD CONSTRAINT "Vote_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Vote" ADD CONSTRAINT "Vote_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Vote" ADD CONSTRAINT "Vote_roundId_fkey" FOREIGN KEY ("roundId") REFERENCES "Round"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Vote" ADD CONSTRAINT "Vote_voterTeamId_fkey" FOREIGN KEY ("voterTeamId") REFERENCES "Team"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Vote" ADD CONSTRAINT "Vote_targetTeamId_fkey" FOREIGN KEY ("targetTeamId") REFERENCES "Team"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Elimination" ADD CONSTRAINT "Elimination_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Elimination" ADD CONSTRAINT "Elimination_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Elimination" ADD CONSTRAINT "Elimination_roundId_fkey" FOREIGN KEY ("roundId") REFERENCES "Round"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Elimination" ADD CONSTRAINT "Elimination_eliminatedTeamId_fkey" FOREIGN KEY ("eliminatedTeamId") REFERENCES "Team"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Score" ADD CONSTRAINT "Score_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Score" ADD CONSTRAINT "Score_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Score" ADD CONSTRAINT "Score_teamId_fkey" FOREIGN KEY ("teamId") REFERENCES "Team"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "Score" ADD CONSTRAINT "Score_roundId_fkey" FOREIGN KEY ("roundId") REFERENCES "Round"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "LeaderboardEntry" ADD CONSTRAINT "LeaderboardEntry_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "LeaderboardEntry" ADD CONSTRAINT "LeaderboardEntry_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "LeaderboardEntry" ADD CONSTRAINT "LeaderboardEntry_teamId_fkey" FOREIGN KEY ("teamId") REFERENCES "Team"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ActivityLog" ADD CONSTRAINT "ActivityLog_eventId_fkey" FOREIGN KEY ("eventId") REFERENCES "Event"("id") ON DELETE CASCADE ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ActivityLog" ADD CONSTRAINT "ActivityLog_zoneId_fkey" FOREIGN KEY ("zoneId") REFERENCES "GameZone"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ActivityLog" ADD CONSTRAINT "ActivityLog_actorUserId_fkey" FOREIGN KEY ("actorUserId") REFERENCES "User"("id") ON DELETE SET NULL ON UPDATE CASCADE;

-- AddForeignKey
ALTER TABLE "ActivityLog" ADD CONSTRAINT "ActivityLog_actorTeamId_fkey" FOREIGN KEY ("actorTeamId") REFERENCES "Team"("id") ON DELETE SET NULL ON UPDATE CASCADE;

