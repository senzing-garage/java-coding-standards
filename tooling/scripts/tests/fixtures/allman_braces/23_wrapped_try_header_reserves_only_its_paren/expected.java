public class Demo
{
    void count(java.sql.Connection conn)
        throws Exception
    {
        if (ready) {
            try (PreparedStatement ps = conn.prepareStatement(
                "SELECT COUNT(*) FROM sz_follow_up_tasks WHERE signature = ?"))
            {
                run(ps);
            }
        }
    }
}
