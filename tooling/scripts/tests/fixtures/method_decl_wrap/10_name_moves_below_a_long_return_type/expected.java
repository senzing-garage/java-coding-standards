public abstract class Demo
{
    public SortedMap<SourceRelationKey, SortedSet<String>>
        getOldRelatedSources()
    {
        return null;
    }

    public static SzCrossSourceRelationCounts
        getCrossSourceAmbiguousMatchSummary(Connection  conn,
                                            String      fromDataSource,
                                            String      toDataSource)
        throws SQLException
    {
        return null;
    }

    public void
        testBackgroundProcessMessagesWhenAlreadyProcessingThrowsException()
        throws Exception
    {
    }

    public Map<SzRecordKeyWithAVeryLongNameIndeed,
               Map<SzRecordKey, SortedSet<SzMatchCounts>>>
        getMatchCounts()
    {
        return null;
    }

    abstract Map<String, SortedMap<String, List<SzMatchCounts>>>
        getCrossSourceMatchCountsByKey();

    public SortedMap<String, String> paramsWrapFirst(String  firstParameter,
                                                     String  secondParameter)
    {
        return null;
    }
}
