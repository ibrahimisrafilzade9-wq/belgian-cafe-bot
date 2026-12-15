namespace CafeAdmin.Data.Models;

/// <summary>Bütün cədvəl sətirlərinin ortaq əsası. Id Supabase-də UUID olduğu üçün string-dir.</summary>
public abstract class Entity
{
    public string Id { get; set; } = "";
}

public static class StatusValues
{
    public const string New = "new";
    public const string Pending = "pending";
    public const string Confirmed = "confirmed";
    public const string Completed = "completed";
    public const string Cancelled = "cancelled";

    public static string Normalize(string? status) => (status ?? "").Trim().ToLowerInvariant();

    public static bool IsOpen(string? status)
    {
        var s = Normalize(status);
        return s is "" or New or Pending;
    }

    public static string ToDisplayText(string? status) => Normalize(status) switch
    {
        "" or New or Pending => "Gözləyir",
        Confirmed => "Təsdiqlənib",
        Completed => "Tamamlandı",
        Cancelled => "Ləğv edildi",
        var other => other
    };
}

public class Business : Entity
{
    public string Name { get; set; } = "";
    public string Address { get; set; } = "";
    public string WorkingHours { get; set; } = "";
    public string MenuUrl { get; set; } = "";
    public string LocationUrl { get; set; } = "";
    public string StylePrompt { get; set; } = "";
    public bool IsActive { get; set; } = true;
    public double? Latitude { get; set; }
    public double? Longitude { get; set; }
}

public class TakeawayOrder : Entity
{
    public string CustomerTelegramId { get; set; } = "";
    public string ItemsSummary { get; set; } = "";
    public string PickupTime { get; set; } = "";
    public decimal TotalPrice { get; set; }
    public string Status { get; set; } = StatusValues.New;
    public DateTime? CreatedAt { get; set; }

    public bool IsOpen => StatusValues.IsOpen(Status);
    public bool IsCompleted => StatusValues.Normalize(Status) == StatusValues.Completed;
    public bool IsCancelled => StatusValues.Normalize(Status) == StatusValues.Cancelled;
}

public class Reservation : Entity
{
    public string CustomerTelegramId { get; set; } = "";
    public string CustomerName { get; set; } = "";
    public string CustomerPhone { get; set; } = "";
    public string ReservationDate { get; set; } = "";
    public string ReservationTime { get; set; } = "";
    public int GuestCount { get; set; }
    public string Status { get; set; } = StatusValues.Confirmed;
    public DateTime? CreatedAt { get; set; }

    public string TimeShort => ReservationTime.Length >= 5 ? ReservationTime[..5] : ReservationTime;
    public bool IsCancelled => StatusValues.Normalize(Status) == StatusValues.Cancelled;
}

public class MenuItem : Entity
{
    public string ItemName { get; set; } = "";
    public decimal Price { get; set; }
    public string IngredientsAndTags { get; set; } = "";
    public bool InStock { get; set; } = true;

    public string StockText => InStock ? "Var" : "Yoxdur";

    /// <summary>"Kateqoriya: Iced Coffee, ..." mətnindən kateqoriyanı çıxarır.</summary>
    public string Category
    {
        get
        {
            const string key = "Kateqoriya:";
            var i = IngredientsAndTags.IndexOf(key, StringComparison.OrdinalIgnoreCase);
            if (i < 0) return "";
            var rest = IngredientsAndTags[(i + key.Length)..];
            var end = rest.IndexOfAny(new[] { ',', '|' });
            return (end >= 0 ? rest[..end] : rest).Trim();
        }
    }
}

public class ChatMessage
{
    public string Role { get; set; } = "";
    public string Content { get; set; } = "";
}

public class Conversation : Entity
{
    public string CustomerTelegramId { get; set; } = "";
    public bool IsHumanTakeover { get; set; }
    public List<ChatMessage> Messages { get; set; } = new();

    public string LastMessage => Messages.Count == 0 ? "" : Messages[^1].Content.Replace('\n', ' ');
}

public class QuestionLog : Entity
{
    public string Topic { get; set; } = "";
    public DateTime? CreatedAt { get; set; }
}

public class DashboardData
{
    public Business Business { get; set; } = new();
    public List<TakeawayOrder> Orders { get; set; } = new();
    public List<Reservation> Reservations { get; set; } = new();
    public List<MenuItem> MenuItems { get; set; } = new();
    public List<Conversation> Conversations { get; set; } = new();
    public List<QuestionLog> QuestionLogs { get; set; } = new();
}

public class TopicStat
{
    public string Topic { get; set; } = "";
    public int Count { get; set; }
    public double Percent { get; set; }
}

public class AnalyticsSummary
{
    public int TotalOrders { get; set; }
    public int OpenOrders { get; set; }
    public int TotalReservations { get; set; }
    public int ActiveReservations { get; set; }
    public int MenuCount { get; set; }
    public int OutOfStock { get; set; }
    public int ConversationCount { get; set; }
    public int HumanTakeovers { get; set; }
    public int QuestionCount { get; set; }
    public List<TopicStat> Topics { get; set; } = new();
}
