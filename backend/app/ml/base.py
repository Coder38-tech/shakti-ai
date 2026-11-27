import abc
from typing import Dict, Any, Optional

class BaseCycloneModel(abc.ABC):
    def __init__(self):
        self.model = None
        self.is_loaded = False
        self.device = "cpu"
        self.load_error: Optional[str] = None

    @abc.abstractmethod
    def load(self, checkpoint_path: str) -> bool:
        """Load model weights from checkpoint."""
        pass

    @abc.abstractmethod
    def validate_input(self, input_data: Any) -> bool:
        """Validate input tensors/data before inference."""
        pass

    @abc.abstractmethod
    def predict(self, input_data: Any) -> Dict[str, Any]:
        """Run inference and return structured outputs."""
        pass

    @abc.abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        """Return registry metadata (name, version, task, etc)."""
        pass
