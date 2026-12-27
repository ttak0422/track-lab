// Package dataset checks the two JSONL record kinds produced by the fetch tools.
// The wire format is the interface with Track. The reader and visualization
// engine live separately in Track and validate incoming files independently.
package dataset

import (
	"fmt"
	"math"
	"strings"
	"time"
)

const SchemaVersion = 1

type Kind string

const (
	KindEvent Kind = "event"
	KindPrice Kind = "price"
)

// Record permits extra fields such as the extracted Markdown or clipping anchor.
type Record map[string]any

func Validate(kind Kind, rec Record) error {
	if rec["version"] != SchemaVersion {
		return fmt.Errorf("expected schema version %d", SchemaVersion)
	}
	stamp, _ := rec["time"].(string)
	switch kind {
	case KindEvent:
		if _, err := time.Parse(time.RFC3339, stamp); err != nil {
			return fmt.Errorf("invalid event time: %w", err)
		}
		if title, _ := rec["title"].(string); strings.TrimSpace(title) == "" {
			return fmt.Errorf("missing event title")
		}
	case KindPrice:
		if _, err := time.Parse(time.DateOnly, stamp); err != nil {
			return fmt.Errorf("invalid price date: %w", err)
		}
		if entity, _ := rec["entity"].(string); strings.TrimSpace(entity) == "" {
			return fmt.Errorf("missing price entity")
		}
		for _, field := range []string{"open", "high", "low", "close", "volume"} {
			value, found := rec[field]
			if !found && field == "volume" {
				continue
			}
			if n, ok := value.(float64); !ok || math.IsNaN(n) || math.IsInf(n, 0) {
				return fmt.Errorf("expected a finite number for %q", field)
			}
		}
	default:
		return fmt.Errorf("unknown kind %q", kind)
	}
	return nil
}

func ValidateRecords(kind Kind, records []Record) error {
	for i, rec := range records {
		if err := Validate(kind, rec); err != nil {
			return fmt.Errorf("record %d: %w", i+1, err)
		}
	}
	return nil
}
