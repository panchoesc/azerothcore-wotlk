/*
 * This file is part of the AzerothCore Project. See AUTHORS file for Copyright information
 *
 * This program is free software; you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation; either version 2 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful, but WITHOUT
 * ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or
 * FITNESS FOR A PARTICULAR PURPOSE. See the GNU General Public License for
 * more details.
 *
 * You should have received a copy of the GNU General Public License along
 * with this program. If not, see <http://www.gnu.org/licenses/>.
 */

#include "CharacterQueries.h"
#include "DatabaseEnv.h"
#include "Guild.h"
#include "IntegrationTestFixture.h"
#include "ScriptDefines/GuildScript.h"
#include "Transaction.h"
#include <memory>
#include <string_view>
#include <vector>

namespace
{
class WithdrawMoneyHookCapture : public GuildScript
{
public:
    struct Call
    {
        uint32 Amount;
        bool IsRepair;
    };

    WithdrawMoneyHookCapture()
        : GuildScript("GuildBankWithdrawMoneyHookCapture", { GUILDHOOK_ON_MEMBER_WITDRAW_MONEY }) { }

    void OnMemberWitdrawMoney(Guild* /*guild*/, Player* /*player*/, uint32& amount, bool isRepair) override
    {
        if (!Capturing)
            return;

        Calls.push_back(Call{ amount, isRepair });
    }

    static void EnsureRegistered()
    {
        if (!Instance)
            Instance = new WithdrawMoneyHookCapture();
    }

    inline static WithdrawMoneyHookCapture* Instance = nullptr;
    inline static bool Capturing = false;
    inline static std::vector<Call> Calls;
};

// The fixture has a real queue but no connection. Report a result for the queued transfers, as a database worker would.
struct TransferWorker : TransactionWithResultTask
{
    static void Finish(TransactionResult::Status status)
    {
        while (std::unique_ptr<SQLOperation> op{ CharacterDatabase.PopQueuedOperationForTest() })
            if (auto* task = dynamic_cast<TransactionWithResultTask*>(op.get()))
                (task->*&TransferWorker::m_result).set_value(TransactionResult{ status });

        Acore::PendingTransfers::Instance().Update();
    }
};

class TestGuild : public Guild
{
public:
    explicit TestGuild(uint32 guildId, uint64 bankMoney)
    {
        m_id = guildId;
        m_name = "TestGuild";
        m_bankMoney = bankMoney;
    }

    void AddRankForTest(uint8 rankId, std::string_view name, uint32 rights, uint32 moneyPerDay)
    {
        ASSERT_EQ(m_ranks.size(), rankId);
        m_ranks.emplace_back(m_id, rankId, name, rights, moneyPerDay);
    }

    void AddMemberForTest(ObjectGuid guid, uint8 rankId)
    {
        m_members.emplace(std::piecewise_construct, std::forward_as_tuple(guid.GetCounter()),
            std::forward_as_tuple(m_id, guid, rankId));
    }

    bool WithdrawWithCommit(WorldSession* session, uint32 amount, bool repair)
    {
        bool const queued = HandleMemberWithdrawMoney(session, amount, repair);
        TransferWorker::Finish(TransactionResult::Committed);
        return queued;
    }

    size_t GetMoneyLogCountForTest() const
    {
        return m_bankEventLog[GUILD_BANK_MAX_TABS].GetGuildLog().size();
    }
};

size_t DrainQueuedCharacterOperations()
{
    size_t count = 0;
    while (SQLOperation* op = CharacterDatabase.PopQueuedOperationForTest())
    {
        ++count;
        delete op;
    }

    return count;
}

class GuildBankWithdrawMoneyTest : public IntegrationTestFixture
{
protected:
    void SetUp() override
    {
        IntegrationTestFixture::SetUp();

        WithdrawMoneyHookCapture::EnsureRegistered();
        WithdrawMoneyHookCapture::Calls.clear();
        WithdrawMoneyHookCapture::Capturing = true;

        CharacterDatabase.InitPreparedStatementSizesForTest(CHAR_STATEMENT_COUNT, 32);
        DrainQueuedCharacterOperations();

        ON_CALL(*GetWorldMock(), getIntConfig(CONFIG_GUILD_BANK_EVENT_LOG_COUNT))
            .WillByDefault(Return(GUILD_BANKLOG_MAX_RECORDS));
        ON_CALL(*GetWorldMock(), getIntConfig(CONFIG_GUILD_EVENT_LOG_COUNT))
            .WillByDefault(Return(GUILD_EVENTLOG_MAX_RECORDS));

        PlayerObj = CreateTestPlayer(9701, "GuildMember");
        PlayerObj->SetMoney(1000);
    }

    void TearDown() override
    {
        WithdrawMoneyHookCapture::Capturing = false;
        WithdrawMoneyHookCapture::Calls.clear();
        DrainQueuedCharacterOperations();

        IntegrationTestFixture::TearDown();
    }

    TestPlayer* PlayerObj = nullptr;
};
} // namespace

TEST_F(GuildBankWithdrawMoneyTest, RepairOnlyRankCannotWithdrawGold)
{
    TestGuild guild(1, 50000);
    guild.AddRankForTest(GR_GUILDMASTER, "Guild Master", GR_RIGHT_ALL, GUILD_WITHDRAW_MONEY_UNLIMITED);
    guild.AddRankForTest(GR_OFFICER, "Repair Only", GR_RIGHT_EMPTY | GR_RIGHT_WITHDRAW_REPAIR, 10000);
    guild.AddMemberForTest(PlayerObj->GetGUID(), GR_OFFICER);

    EXPECT_FALSE(guild.HandleMemberWithdrawMoney(PlayerObj->GetSession(), 5000, false));
    EXPECT_EQ(PlayerObj->GetMoney(), 1000u);
    EXPECT_EQ(guild.GetTotalBankMoney(), 50000u);
    EXPECT_EQ(guild.GetMember(PlayerObj->GetGUID())->GetBankWithdrawValue(GUILD_BANK_MAX_TABS), 0);
    EXPECT_EQ(guild.GetMoneyLogCountForTest(), 0u);
    EXPECT_TRUE(WithdrawMoneyHookCapture::Calls.empty());
    EXPECT_EQ(DrainQueuedCharacterOperations(), 0u);
}

TEST_F(GuildBankWithdrawMoneyTest, RepairOnlyRankCanRepairFromGuildBank)
{
    TestGuild guild(1, 50000);
    guild.AddRankForTest(GR_GUILDMASTER, "Guild Master", GR_RIGHT_ALL, GUILD_WITHDRAW_MONEY_UNLIMITED);
    guild.AddRankForTest(GR_OFFICER, "Repair Only", GR_RIGHT_EMPTY | GR_RIGHT_WITHDRAW_REPAIR, 10000);
    guild.AddMemberForTest(PlayerObj->GetGUID(), GR_OFFICER);

    EXPECT_TRUE(guild.WithdrawWithCommit(PlayerObj->GetSession(), 3000, true));
    EXPECT_EQ(PlayerObj->GetMoney(), 1000u);
    EXPECT_EQ(guild.GetTotalBankMoney(), 47000u);
    EXPECT_EQ(guild.GetMember(PlayerObj->GetGUID())->GetBankWithdrawValue(GUILD_BANK_MAX_TABS), 3000);
    EXPECT_EQ(guild.GetMoneyLogCountForTest(), 1u);
    ASSERT_EQ(WithdrawMoneyHookCapture::Calls.size(), 1u);
    EXPECT_EQ(WithdrawMoneyHookCapture::Calls[0].Amount, 3000u);
    EXPECT_TRUE(WithdrawMoneyHookCapture::Calls[0].IsRepair);
}

TEST_F(GuildBankWithdrawMoneyTest, WithdrawGoldRankCanWithdrawGoldButNotRepair)
{
    TestGuild guild(1, 50000);
    guild.AddRankForTest(GR_GUILDMASTER, "Guild Master", GR_RIGHT_ALL, GUILD_WITHDRAW_MONEY_UNLIMITED);
    guild.AddRankForTest(GR_OFFICER, "Gold Only", GR_RIGHT_EMPTY | GR_RIGHT_WITHDRAW_GOLD, 10000);
    guild.AddMemberForTest(PlayerObj->GetGUID(), GR_OFFICER);

    EXPECT_TRUE(guild.WithdrawWithCommit(PlayerObj->GetSession(), 4000, false));
    EXPECT_EQ(PlayerObj->GetMoney(), 5000u);
    EXPECT_EQ(guild.GetTotalBankMoney(), 46000u);
    EXPECT_EQ(guild.GetMember(PlayerObj->GetGUID())->GetBankWithdrawValue(GUILD_BANK_MAX_TABS), 4000);
    EXPECT_EQ(guild.GetMoneyLogCountForTest(), 1u);
    ASSERT_EQ(WithdrawMoneyHookCapture::Calls.size(), 1u);
    EXPECT_EQ(WithdrawMoneyHookCapture::Calls[0].Amount, 4000u);
    EXPECT_FALSE(WithdrawMoneyHookCapture::Calls[0].IsRepair);

    EXPECT_FALSE(guild.HandleMemberWithdrawMoney(PlayerObj->GetSession(), 1000, true));
    EXPECT_EQ(PlayerObj->GetMoney(), 5000u);
    EXPECT_EQ(guild.GetTotalBankMoney(), 46000u);
    EXPECT_EQ(WithdrawMoneyHookCapture::Calls.size(), 1u);
}

TEST_F(GuildBankWithdrawMoneyTest, NothingChangesBeforeTheCommit)
{
    TestGuild guild(1, 50000);
    guild.AddRankForTest(GR_GUILDMASTER, "Guild Master", GR_RIGHT_ALL, GUILD_WITHDRAW_MONEY_UNLIMITED);
    guild.AddRankForTest(GR_OFFICER, "Gold Only", GR_RIGHT_EMPTY | GR_RIGHT_WITHDRAW_GOLD, 10000);
    guild.AddMemberForTest(PlayerObj->GetGUID(), GR_OFFICER);
    WorldSession* session = PlayerObj->GetSession();

    ASSERT_TRUE(guild.HandleMemberWithdrawMoney(session, 4000, false));
    EXPECT_TRUE(session->TransferPending());
    EXPECT_TRUE(guild.BankLocked());
    EXPECT_EQ(PlayerObj->GetMoney(), 1000u);
    EXPECT_EQ(guild.GetTotalBankMoney(), 50000u);

    // A second change must wait for the first one, and an unfinished commit does not hold the world.
    EXPECT_FALSE(guild.HandleMemberWithdrawMoney(session, 1000, false));
    Acore::PendingTransfers::Instance().Update();
    EXPECT_TRUE(session->TransferPending());

    // Gold that arrives in the meantime is kept.
    PlayerObj->SetMoney(1500);
    TransferWorker::Finish(TransactionResult::Committed);
    EXPECT_FALSE(session->TransferPending());
    EXPECT_FALSE(guild.BankLocked());
    EXPECT_EQ(PlayerObj->GetMoney(), 5500u);
    EXPECT_EQ(guild.GetTotalBankMoney(), 46000u);
}

TEST_F(GuildBankWithdrawMoneyTest, CommitAfterDisbandOnlySettlesTheGold)
{
    auto guild = std::make_unique<TestGuild>(1, 50000);
    guild->AddRankForTest(GR_GUILDMASTER, "Guild Master", GR_RIGHT_ALL, GUILD_WITHDRAW_MONEY_UNLIMITED);
    guild->AddMemberForTest(PlayerObj->GetGUID(), GR_GUILDMASTER);

    ASSERT_TRUE(guild->HandleMemberWithdrawMoney(PlayerObj->GetSession(), 4000, false));
    guild.reset();
    TransferWorker::Finish(TransactionResult::Committed);
    EXPECT_EQ(PlayerObj->GetMoney(), 5000u);
    EXPECT_FALSE(PlayerObj->GetSession()->TransferPending());
}

TEST_F(GuildBankWithdrawMoneyTest, RepairPaysForWhatTheAllowanceCovers)
{
    TestGuild guild(1, 50000);
    guild.AddRankForTest(GR_GUILDMASTER, "Guild Master", GR_RIGHT_ALL, GUILD_WITHDRAW_MONEY_UNLIMITED);
    guild.AddRankForTest(GR_OFFICER, "Repair Only", GR_RIGHT_EMPTY | GR_RIGHT_WITHDRAW_REPAIR, 10000);
    guild.AddMemberForTest(PlayerObj->GetGUID(), GR_OFFICER);

    EXPECT_EQ(guild.HandleMemberRepair(PlayerObj->GetSession(),
        { { ObjectGuid::Empty, 6000 }, { ObjectGuid::Empty, 7000 }, { ObjectGuid::Empty, 3000 } }), 9000u);
    TransferWorker::Finish(TransactionResult::Committed);
    EXPECT_EQ(PlayerObj->GetMoney(), 1000u);
    EXPECT_EQ(guild.GetTotalBankMoney(), 41000u);
    EXPECT_EQ(guild.GetMember(PlayerObj->GetGUID())->GetBankWithdrawValue(GUILD_BANK_MAX_TABS), 9000);
    EXPECT_EQ(guild.GetMoneyLogCountForTest(), 2u);
}

TEST_F(GuildBankWithdrawMoneyTest, FailedTransferReloadsThePlayerAndUnlocks)
{
    WorldSession* session = PlayerObj->GetSession();
    TransactionResult::Status seen = TransactionResult::Committed;
    Acore::TransferResource const auction{ Acore::TransferResource::Kind::Auction, 7 };
    Acore::PendingTransfers::Instance().Submit({ PlayerObj }, nullptr, CharacterDatabase.BeginTransaction(),
        [&](TransactionResult result)
    {
        EXPECT_FALSE(session->TransferPending());
        seen = result.status;
        session->RequireTransferReload();
    }, auction);

    EXPECT_TRUE(Acore::PendingTransfers::Instance().Busy(auction));
    EXPECT_TRUE(session->DeferSave());
    TransferWorker::Finish(TransactionResult::Rejected);
    EXPECT_EQ(seen, TransactionResult::Rejected);
    EXPECT_FALSE(Acore::PendingTransfers::Instance().Busy(auction));
    EXPECT_TRUE(session->NeedsTransferReload());
    EXPECT_EQ(DrainQueuedCharacterOperations(), 0u);
}

// A trade gives the player gold while a deposit waits for the bank. If the trade is refused, the deposit must not
// spend the gold that the partner keeps.
TEST_F(GuildBankWithdrawMoneyTest, RefusedTransferDropsTheWaitingDeposit)
{
    TestGuild guild(1, 50000);
    guild.AddRankForTest(GR_GUILDMASTER, "Guild Master", GR_RIGHT_ALL, GUILD_WITHDRAW_MONEY_UNLIMITED);
    guild.AddMemberForTest(PlayerObj->GetGUID(), GR_GUILDMASTER);

    WorldSession* session = PlayerObj->GetSession();
    session->RetryPacket(WorldPacket(CMSG_GUILD_BANK_DEPOSIT_MONEY));
    ASSERT_TRUE(session->PacketWaiting());

    PlayerObj->SetMoney(6000);
    Acore::PendingTransfers::Instance().Submit({ PlayerObj }, nullptr, CharacterDatabase.BeginTransaction(),
        [session](TransactionResult) { session->RequireTransferReload(); });
    TransferWorker::Finish(TransactionResult::Rejected);

    EXPECT_FALSE(session->PacketWaiting());
    EXPECT_EQ(session->NextQueuedPacket(), nullptr);

    guild.HandleMemberDepositMoney(session, 6000);
    EXPECT_FALSE(guild.HandleMemberWithdrawMoney(session, 1000, false));
    EXPECT_FALSE(session->TransferPending());
    EXPECT_FALSE(guild.BankLocked());
    EXPECT_EQ(guild.GetTotalBankMoney(), 50000u);
    EXPECT_EQ(DrainQueuedCharacterOperations(), 0u);
}

TEST_F(GuildBankWithdrawMoneyTest, GuildMasterCanWithdrawGoldAndRepair)
{
    TestGuild guild(1, 50000);
    guild.AddRankForTest(GR_GUILDMASTER, "Guild Master", GR_RIGHT_EMPTY, 0);
    guild.AddMemberForTest(PlayerObj->GetGUID(), GR_GUILDMASTER);

    EXPECT_TRUE(guild.WithdrawWithCommit(PlayerObj->GetSession(), 5000, false));
    EXPECT_EQ(PlayerObj->GetMoney(), 6000u);
    EXPECT_EQ(guild.GetTotalBankMoney(), 45000u);
    EXPECT_EQ(guild.GetMoneyLogCountForTest(), 1u);
    ASSERT_EQ(WithdrawMoneyHookCapture::Calls.size(), 1u);
    EXPECT_EQ(WithdrawMoneyHookCapture::Calls[0].Amount, 5000u);
    EXPECT_FALSE(WithdrawMoneyHookCapture::Calls[0].IsRepair);

    EXPECT_TRUE(guild.WithdrawWithCommit(PlayerObj->GetSession(), 2000, true));
    EXPECT_EQ(PlayerObj->GetMoney(), 6000u);
    EXPECT_EQ(guild.GetTotalBankMoney(), 43000u);
    EXPECT_EQ(guild.GetMoneyLogCountForTest(), 2u);
    ASSERT_EQ(WithdrawMoneyHookCapture::Calls.size(), 2u);
    EXPECT_EQ(WithdrawMoneyHookCapture::Calls[1].Amount, 2000u);
    EXPECT_TRUE(WithdrawMoneyHookCapture::Calls[1].IsRepair);
}

TEST_F(GuildBankWithdrawMoneyTest, ZeroAmountWithoutWithdrawGoldRightIsRefused)
{
    TestGuild guild(1, 50000);
    guild.AddRankForTest(GR_GUILDMASTER, "Guild Master", GR_RIGHT_ALL, GUILD_WITHDRAW_MONEY_UNLIMITED);
    guild.AddRankForTest(GR_OFFICER, "Repair Only", GR_RIGHT_EMPTY | GR_RIGHT_WITHDRAW_REPAIR, 10000);
    guild.AddMemberForTest(PlayerObj->GetGUID(), GR_OFFICER);

    EXPECT_FALSE(guild.HandleMemberWithdrawMoney(PlayerObj->GetSession(), 0, false));
    EXPECT_EQ(guild.GetMoneyLogCountForTest(), 0u);
    EXPECT_TRUE(WithdrawMoneyHookCapture::Calls.empty());
    EXPECT_EQ(DrainQueuedCharacterOperations(), 0u);
}
