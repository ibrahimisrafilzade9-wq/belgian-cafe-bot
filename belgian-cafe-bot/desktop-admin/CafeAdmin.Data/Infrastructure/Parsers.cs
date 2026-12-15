using System.Globalization;
using System.Text.Json;
using CafeAdmin.Data.Models;

namespace CafeAdmin.Data.Infrastructure;

/// <summary>
/// JSON-u əl ilə və toleranslı oxuyur: id UUID də, rəqəm də ola bilər; sahə yoxdursa və ya null-dursa xəta atmır.
/// </summary>
public static class Parsers
{
    private static bool TryGet(JsonElement e, string name, out JsonElement value)
    {
        value = default;
        return e.ValueKind == JsonValueKind.Object && e.TryGetProperty(name, out value)
               && value.ValueKind is not (JsonValueKind.Null or JsonValueKind.Undefined);
    }

    public static string Str(JsonElement e, string name, string def = "")
    {
        if (!TryGet(e, name, out var p)) return def;
        return p.ValueKind switch
        {
            JsonValueKind.String => p.GetString() ?? def,
            JsonValueKind.True => "true",
            JsonValueKind.False => "false",
            _ => p.GetRawText()
        };
    }

    public static bool Bool(JsonElement e, string name, bool def)
    {
        if (!TryGet(e, name, out var p)) return def;
        return p.ValueKind switch
        {
            JsonValueKind.True => true,
            JsonValueKind.False => false,
            JsonValueKind.String => bool.TryParse(p.GetString(), out var b) ? b : def,
            _ => def
        };
    }

    public static decimal Dec(JsonElement e, string name, decimal def = 0)
    {
        if (!TryGet(e, name, out var p)) return def;
        if (p.ValueKind == JsonValueKind.Number && p.TryGetDecimal(out var d)) return d;
        if (p.ValueKind == JsonValueKind.String &&
            decimal.TryParse(p.GetString(), NumberStyles.Any, CultureInfo.InvariantCulture, out var s)) return s;
        return def;
    }

    public static int Int(JsonElement e, string name, int def = 0) => (int)Dec(e, name, def);

    public static double? NullableDouble(JsonElement e, string name)
    {
        if (!TryGet(e, name, out var p)) return null;
        if (p.ValueKind == JsonValueKind.Number) return p.GetDouble();
        if (p.ValueKind == JsonValueKind.String &&
            double.TryParse(p.GetString(), NumberStyles.Any, CultureInfo.InvariantCulture, out var d)) return d;
        return null;
    }

    public static DateTime? Date(JsonElement e, string name)
    {
        var s = Str(e, name);
        if (s.Length == 0) return null;
        return DateTime.TryParse(s, CultureInfo.InvariantCulture,
            DateTimeStyles.AdjustToUniversal | DateTimeStyles.AssumeUniversal, out var dt)
            ? dt.ToLocalTime() : null;
    }

    private static List<T> ReadList<T>(JsonElement root, string name, Func<JsonElement, T> map)
    {
        var result = new List<T>();
        if (TryGet(root, name, out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var item in arr.EnumerateArray()) result.Add(map(item));
        return result;
    }

    public static Business ParseBusiness(JsonElement e) => new()
    {
        Id = Str(e, "id"),
        Name = Str(e, "name"),
        Address = Str(e, "address"),
        WorkingHours = Str(e, "working_hours"),
        MenuUrl = Str(e, "menu_url"),
        LocationUrl = Str(e, "location_url"),
        StylePrompt = Str(e, "custom_style_prompt"),
        IsActive = Bool(e, "is_bot_active", true),
        Latitude = NullableDouble(e, "latitude"),
        Longitude = NullableDouble(e, "longitude")
    };

    public static TakeawayOrder ParseOrder(JsonElement e) => new()
    {
        Id = Str(e, "id"),
        CustomerTelegramId = Str(e, "customer_telegram_id"),
        ItemsSummary = Str(e, "items_summary"),
        PickupTime = Str(e, "pickup_time"),
        TotalPrice = Dec(e, "total_price"),
        Status = Str(e, "status", StatusValues.New),
        CreatedAt = Date(e, "created_at")
    };

    public static Reservation ParseReservation(JsonElement e) => new()
    {
        Id = Str(e, "id"),
        CustomerTelegramId = Str(e, "customer_telegram_id"),
        CustomerName = Str(e, "customer_name"),
        CustomerPhone = Str(e, "customer_phone"),
        ReservationDate = Str(e, "reservation_date"),
        ReservationTime = Str(e, "reservation_time"),
        GuestCount = Int(e, "guest_count"),
        Status = Str(e, "status", StatusValues.Confirmed),
        CreatedAt = Date(e, "created_at")
    };

    public static MenuItem ParseMenuItem(JsonElement e) => new()
    {
        Id = Str(e, "id"),
        ItemName = Str(e, "item_name"),
        Price = Dec(e, "price"),
        IngredientsAndTags = Str(e, "ingredients_and_tags"),
        InStock = Bool(e, "is_available", true)
    };

    public static Conversation ParseConversation(JsonElement e)
    {
        var c = new Conversation
        {
            Id = Str(e, "id"),
            CustomerTelegramId = Str(e, "customer_telegram_id"),
            IsHumanTakeover = Bool(e, "is_human_takeover", false)
        };

        if (TryGet(e, "messages", out var m))
        {
            // jsonb massiv və ya mətn kimi saxlanmış JSON ola bilər
            if (m.ValueKind == JsonValueKind.String)
            {
                try { using var d = JsonDocument.Parse(m.GetString() ?? "[]"); m = d.RootElement.Clone(); }
                catch (JsonException) { m = default; }
            }
            if (m.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in m.EnumerateArray())
                    c.Messages.Add(new ChatMessage { Role = Str(item, "role"), Content = Str(item, "content") });
            }
        }
        return c;
    }

    public static QuestionLog ParseQuestionLog(JsonElement e) => new()
    {
        Id = Str(e, "id"),
        Topic = Str(e, "topic"),
        CreatedAt = Date(e, "created_at")
    };

    public static DashboardData Dashboard(JsonElement root)
    {
        TryGet(root, "business", out var biz);
        return new DashboardData
        {
            Business = ParseBusiness(biz),
            Orders = ReadList(root, "orders", ParseOrder),
            Reservations = ReadList(root, "reservations", ParseReservation),
            MenuItems = ReadList(root, "menu_items", ParseMenuItem),
            Conversations = ReadList(root, "conversations", ParseConversation),
            QuestionLogs = ReadList(root, "question_logs", ParseQuestionLog)
        };
    }
}
