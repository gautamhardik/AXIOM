class DiffEngine:
    @staticmethod
    def compare(old_data: list, new_data: list, entity_key: str, value_key: str, epsilon: float = 0.001) -> dict:
        """
        Calculates epsilon-protected relative change and entity diffs.
        """
        old_map = {str(row[entity_key]): row[value_key] for row in old_data if entity_key in row and value_key in row}
        new_map = {str(row[entity_key]): row[value_key] for row in new_data if entity_key in row and value_key in row}
        
        diffs = []
        added = []
        removed = []
        for key in set(old_map.keys()).union(new_map.keys()):
            in_old = key in old_map
            in_new = key in new_map
            ov = old_map.get(key, 0.0)
            nv = new_map.get(key, 0.0)
            abs_diff = nv - ov
            
            if not in_old and in_new:
                change_type = "ADDED"
                added.append(key)
            elif in_old and not in_new:
                change_type = "REMOVED"
                removed.append(key)
            elif abs(abs_diff) > epsilon:
                change_type = "MODIFIED"
            else:
                change_type = "UNCHANGED"

            # Epsilon protection for zero division
            if abs(ov) > epsilon:
                rel = abs_diff / ov
            else:
                rel = 1.0 if nv > epsilon else 0.0
                
            diffs.append({
                "entity": key,
                "change_type": change_type,
                "type": change_type,
                "old_value": ov,
                "new_value": nv,
                "absolute_diff": abs_diff,
                "relative_diff": rel
            })
            
        diffs.sort(key=lambda x: abs(x["absolute_diff"]), reverse=True)
        return {
            "changes": diffs,
            "added_entities": added,
            "removed_entities": removed,
            "top_gainers": [d for d in diffs if d["absolute_diff"] > 0][:3],
            "top_losers": [d for d in diffs if d["absolute_diff"] < 0][:3]
        }

