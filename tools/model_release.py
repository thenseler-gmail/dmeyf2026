"""CLI compatibility wrapper; verification/installation live in the runtime package."""
from churn_pipeline.releases import canonical, digest, install, main, verify

if __name__ == '__main__':
    main()
