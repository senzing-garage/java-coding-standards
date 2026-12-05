public class Demo
{
    public boolean equals(Object obj)
    {
        SzSourceSummary other = (SzSourceSummary) obj;
        return Objects.equals(this.dataSource, other.dataSource)
            && this.entityCount == other.entityCount
            && this.recordCount == other.recordCount
            && this.unmatchedRecordCount == other.unmatchedRecordCount
            && Objects.equals(this.crossSummaries, other.crossSummaries);
    }

    void pages()
    {
        for (SzBoundType boundType : SzBoundType.values()) {
            for (Integer sampleSize : sampleSizes) {
                for (RepositoryType repoType : repoTypes) {
                    while (lastExpected == null
                           || (boundType.isLower()
                               && lastExpected.getPageMaximumValue()
                                  < maxEntityId)
                           || (boundType.isUpper()
                               && lastExpected.getPageMinimumValue()
                                  > minEntityId))
                    {
                        run();
                    }
                    while (lastExpected == null
                           || boundType.isLower())
                    {
                        run();
                    }
                }
            }
        }
    }
}
