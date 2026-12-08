import Box from "@cloudscape-design/components/box";
import Spinner from "@cloudscape-design/components/spinner";

export default function LoadingScreen() {
  return (
    <Box textAlign="center" padding={{ vertical: "xxl" }}>
      <Spinner size="large" />
    </Box>
  );
}
